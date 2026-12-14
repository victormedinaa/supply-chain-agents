"""Classical ordering policies, vectorised over a batch of episodes.

Parameters are arrays of shape (E, n): one row per episode, so a batch can
evaluate several parameter candidates at once.
"""

from collections import deque
from enum import StrEnum

import numpy as np
import numpy.typing as npt

from bullwhip_bench.policies.protocol import DAYS_PER_WEEK, IntArray, PolicyContext
from bullwhip_bench.simulation import Observation

FloatArray = npt.NDArray[np.float64]
FORECAST_WINDOW_DAYS = 14
STERMAN_SMOOTHING = 0.36
STERMAN_STOCK_ADJUSTMENT = 0.26
STERMAN_SUPPLY_LINE_WEIGHT = 0.34
STERMAN_DESIRED_COVER_DAYS = 4.0


def _bounded(orders: FloatArray, context: PolicyContext) -> IntArray:
    return np.asarray(np.clip(np.rint(orders), 0, context.max_order), dtype=np.int64)


class BaseStock:
    """Order up to a fixed level of inventory position at every stage.

    Parameters
    ----------
    levels
        Order-up-to levels in units, shape (E, n).
    """

    def __init__(self, context: PolicyContext, levels: FloatArray) -> None:
        self.context = context
        self.levels = levels

    def reset(self, n_episodes: int) -> None:
        """Stateless; nothing to clear."""

    def decide(self, observation: Observation) -> IntArray:
        """Order the gap between the level and the inventory position."""
        return _bounded(self.levels - observation.inventory_position, self.context)


class PeriodicBaseStock:
    """Base-stock that reviews a stage only on days whose order meets a sailing.

    An order placed at the end of day ``t`` reaches the upstream stage at
    ``t + order_delay_days``, is shipped from stock that day and departs only
    if the stage's inbound leg sails that weekday. An order placed on any
    other day waits on the dock for the next sailing and pays one more fixed
    fee for nothing, so this policy orders up to its level only on the days
    given by :meth:`PolicyContext.sailing_aligned_order_days`. On a daily leg
    it is identical to :class:`BaseStock`.

    Parameters
    ----------
    levels
        Order-up-to levels in units, shape (E, n).
    """

    def __init__(self, context: PolicyContext, levels: FloatArray) -> None:
        self.context = context
        self.levels = levels
        self.review_days = context.sailing_aligned_order_days()

    def reset(self, n_episodes: int) -> None:
        """Stateless; nothing to clear."""

    def decide(self, observation: Observation) -> IntArray:
        """Order the gap to the level at stages under review today, else nothing."""
        reviewing = self.review_days[observation.day % DAYS_PER_WEEK]
        gap = np.where(reviewing, self.levels - observation.inventory_position, 0.0)
        return _bounded(gap, self.context)


class ReorderPointOrderUpTo:
    """(s, S): when the inventory position falls below ``s``, order up to ``s + q``.

    Differs from base-stock only when orders carry a fixed cost (Scarf 1960).

    Parameters
    ----------
    reorder_points, order_quantities
        ``s`` and ``S - s`` in units, each shape (E, n).
    """

    def __init__(
        self, context: PolicyContext, reorder_points: FloatArray, order_quantities: FloatArray
    ) -> None:
        self.context = context
        self.reorder_points = reorder_points
        self.order_up_to = reorder_points + order_quantities

    def reset(self, n_episodes: int) -> None:
        """Stateless; nothing to clear."""

    def decide(self, observation: Observation) -> IntArray:
        """Order up to ``S`` where the position is below ``s``, else nothing."""
        position = observation.inventory_position
        gap = np.where(position < self.reorder_points, self.order_up_to - position, 0.0)
        return _bounded(gap, self.context)


class StermanHeuristic:
    """Anchoring-and-adjustment ordering rule of Sterman (1989).

    ``order = max(0, L + a_s (S* - S - b SL))`` with ``L`` an exponentially
    smoothed forecast of incoming demand (weight ``theta``), ``S`` on hand
    minus backlog and ``SL`` the supply line. ``theta``, ``a_s`` and ``b`` are
    the means of the 44 subjects' estimates in Sterman (1989), Table 4; ``S*`` is
    ``STERMAN_DESIRED_COVER_DAYS`` days of mean demand. The rule is not tuned.
    """

    def __init__(self, context: PolicyContext) -> None:
        self.context = context
        self.desired_stock = STERMAN_DESIRED_COVER_DAYS * context.mean_demand
        self.expected_demand = np.empty((0, context.chain.n_stages))

    def reset(self, n_episodes: int) -> None:
        """Start every forecast at the mean demand."""
        shape = (n_episodes, self.context.chain.n_stages)
        self.expected_demand = np.full(shape, self.context.mean_demand)

    def decide(self, observation: Observation) -> IntArray:
        """Smooth the forecast, then anchor on it and adjust towards the desired stock."""
        self.expected_demand = (
            STERMAN_SMOOTHING * observation.incoming
            + (1 - STERMAN_SMOOTHING) * self.expected_demand
        )
        effective_stock = observation.on_hand - observation.backlog
        weighted_supply_line = STERMAN_SUPPLY_LINE_WEIGHT * observation.on_order
        adjustment = STERMAN_STOCK_ADJUSTMENT * (
            self.desired_stock - effective_stock - weighted_supply_line
        )
        return _bounded(self.expected_demand + adjustment, self.context)


class InformationRegime(StrEnum):
    """Demand signal an upstream stage forecasts from."""

    LOCAL = "local"
    SHARED_POS = "shared_pos"


class ForecastOrderUpTo:
    """Order up to ``cover`` days of a moving-average forecast.

    With ``LOCAL`` information each stage forecasts from the orders it
    receives; with ``SHARED_POS`` every stage forecasts from customer demand at
    the retailer, the information-sharing regime of Chen et al. (2000).

    Parameters
    ----------
    cover_days
        Days of forecast demand to hold as inventory position, shape (E, n).
    """

    def __init__(
        self, context: PolicyContext, cover_days: FloatArray, regime: InformationRegime
    ) -> None:
        self.context = context
        self.cover_days = cover_days
        self.regime = regime
        self.history: deque[FloatArray] = deque(maxlen=FORECAST_WINDOW_DAYS)

    def reset(self, n_episodes: int) -> None:
        """Fill the forecast window with the mean demand."""
        start = np.full((n_episodes, self.context.chain.n_stages), self.context.mean_demand)
        self.history = deque([start] * FORECAST_WINDOW_DAYS, maxlen=FORECAST_WINDOW_DAYS)

    def decide(self, observation: Observation) -> IntArray:
        """Update the forecast with today's signal and order up to the cover."""
        self.history.append(self._signal(observation))
        forecast = np.mean(np.stack(self.history), axis=0)
        gap = self.cover_days * forecast - observation.inventory_position
        return _bounded(gap, self.context)

    def _signal(self, observation: Observation) -> FloatArray:
        if self.regime is InformationRegime.SHARED_POS:
            pos = observation.pos_demand[:, None].astype(np.float64)
            return np.asarray(np.broadcast_to(pos, observation.incoming.shape), dtype=np.float64)
        return observation.incoming.astype(np.float64)


class RandomWithinBounds:
    """Uniform integer orders between 0 and twice the mean demand; a floor, not a strategy."""

    def __init__(self, context: PolicyContext) -> None:
        self.context = context
        self.rng = np.random.default_rng(context.seed)

    def reset(self, n_episodes: int) -> None:
        """Restart the generator so a batch is reproducible."""
        self.rng = np.random.default_rng(self.context.seed)

    def decide(self, observation: Observation) -> IntArray:
        """Draw one order per episode and stage."""
        high = round(2 * self.context.mean_demand)
        return np.asarray(
            self.rng.integers(0, high + 1, size=observation.on_hand.shape), dtype=np.int64
        )
