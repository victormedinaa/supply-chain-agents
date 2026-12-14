"""Daily serial supply chain with sailing calendars, vectorised over episodes.

Each simulated day runs these events for every episode at once:

1. Shipments due today arrive at their stage.
2. Each stage sees its demand: customer demand at the retailer, the order
   placed ``order_delay_days`` ago by the stage below elsewhere.
3. Each stage ships its backlog plus new demand from stock, as far as stock
   allows; the rest is backlogged. Shipments go to the dock of the leg below.
   The supplier ships every order in full to the mainland dock.
4. Each leg with a scheduled, non-cancelled sailing today loads its whole dock;
   the load arrives after ``transit_days`` plus the sailing's delay.
5. Holding and backorder costs are charged on end-of-day stock and backlog.

Policies then order at the end of the day; each positive order costs the
stage's fixed order cost. The step API mirrors Gymnasium's
``(observation, reward, terminated, truncated, info)`` without importing it.
"""

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from bullwhip_bench.chain import ChainSpec
from bullwhip_bench.scenario import Scenario

IntArray = npt.NDArray[np.int64]
FloatArray = npt.NDArray[np.float64]


class OrderShapeError(ValueError):
    """Raised when orders do not have shape (episodes, stages) or are negative."""


@dataclass(frozen=True)
class Observation:
    """State every stage can see at the end of a day; arrays have shape (E, n) or (E,).

    Attributes
    ----------
    day
        Index of the day that just ended.
    on_hand
        Stock on hand per stage.
    backlog
        Unfilled demand owed downstream per stage.
    on_order
        Ordered by the stage and not yet received.
    incoming
        Demand each stage saw today (orders from below; customer demand at the retailer).
    pos_demand
        Customer demand at the retailer today, shape (E,).
    """

    day: int
    on_hand: IntArray
    backlog: IntArray
    on_order: IntArray
    incoming: IntArray
    pos_demand: IntArray

    @property
    def inventory_position(self) -> IntArray:
        """On hand minus backlog plus on order, shape (E, n)."""
        return np.asarray(self.on_hand - self.backlog + self.on_order, dtype=np.int64)


@dataclass
class Trajectory:
    """Daily record of a batch, filled by :class:`SerialChainEnv`.

    Attributes
    ----------
    demand
        Shape (E, T).
    served_from_stock
        Customer demand of the day served the same day, shape (E, T).
    orders, on_hand, backlog, cost
        Shape (E, n, T); ``cost`` includes fixed order costs of that day's orders.
    """

    demand: IntArray
    served_from_stock: IntArray
    orders: IntArray
    on_hand: IntArray
    backlog: IntArray
    cost: FloatArray

    @classmethod
    def empty(cls, n_episodes: int, n_stages: int, n_days: int) -> "Trajectory":
        """All-zero record of the given size."""
        stage_shape = (n_episodes, n_stages, n_days)
        return cls(
            demand=np.zeros((n_episodes, n_days), dtype=np.int64),
            served_from_stock=np.zeros((n_episodes, n_days), dtype=np.int64),
            orders=np.zeros(stage_shape, dtype=np.int64),
            on_hand=np.zeros(stage_shape, dtype=np.int64),
            backlog=np.zeros(stage_shape, dtype=np.int64),
            cost=np.zeros(stage_shape, dtype=np.float64),
        )


@dataclass
class FlowCounters:
    """Initial stock and cumulative units supplied and delivered to customers, shape (E,)."""

    initial: IntArray
    supplied: IntArray
    delivered: IntArray


class SerialChainEnv:
    """Batch of E independent episodes of one chain over one scenario.

    Parameters
    ----------
    chain
        Stages, legs and costs.
    scenario
        Demand and sailing outcomes; fixes E and the number of days T.
    initial_on_hand
        Starting stock per stage, shape (n,).
    """

    def __init__(self, chain: ChainSpec, scenario: Scenario, initial_on_hand: IntArray) -> None:
        self.chain = chain
        self.scenario = scenario
        self._initial_on_hand = np.asarray(initial_on_hand, dtype=np.int64)
        self._transit = np.array([link.config.transit_days for link in chain.links])
        self._order_delay = np.array([link.config.order_delay_days for link in chain.links])
        self._episode_index = np.arange(scenario.n_episodes)
        self.reset()

    @property
    def n_days(self) -> int:
        """Number of days T in an episode."""
        return self.scenario.n_days

    def reset(self) -> tuple[Observation, dict[str, object]]:
        """Start all episodes and simulate day 0.

        Returns
        -------
        tuple
            The end-of-day-0 observation and an empty info dict.
        """
        n_ep, n_st, n_days = self.scenario.n_episodes, self.chain.n_stages, self.n_days
        buffer = n_days + int(self._transit.max()) + _max_delay(self.scenario) + 1
        self._on_hand = np.tile(self._initial_on_hand, (n_ep, 1))
        self._backlog = np.zeros((n_ep, n_st), dtype=np.int64)
        self._on_order = np.zeros((n_ep, n_st), dtype=np.int64)
        self._dock = np.zeros((n_ep, n_st), dtype=np.int64)
        self._arrivals = np.zeros((n_ep, n_st, buffer), dtype=np.int64)
        pipe_length = n_days + int(self._order_delay.max()) + 1
        self._order_pipe = np.zeros((n_ep, n_st, pipe_length), dtype=np.int64)
        self.trajectory = Trajectory.empty(n_ep, n_st, n_days)
        self.counters = FlowCounters(
            supplied=np.zeros(n_ep, dtype=np.int64),
            delivered=np.zeros(n_ep, dtype=np.int64),
            initial=self._on_hand.sum(axis=1),
        )
        self._day = 0
        return self._simulate_day(0), {}

    def step(
        self, orders: IntArray
    ) -> tuple[Observation, FloatArray, bool, bool, dict[str, object]]:
        """Place the end-of-day orders and simulate the next day.

        Parameters
        ----------
        orders
            Non-negative integer orders, shape (E, n).

        Returns
        -------
        tuple
            Next observation, reward (minus the cost of the order and of the next
            day, shape (E,)), ``terminated`` (always False), ``truncated`` (True
            after the last day) and an empty info dict. After truncation the
            observation repeats the last day.

        Raises
        ------
        OrderShapeError
            If ``orders`` has the wrong shape or negative entries.
        """
        orders = self._validated(orders)
        today = self._day
        fixed_cost = self.chain.fixed_order * (orders > 0)
        self._place_orders(today, orders, fixed_cost)
        if today + 1 >= self.n_days:
            return self._observation(today), -fixed_cost.sum(axis=1), False, True, {}
        self._day = today + 1
        observation = self._simulate_day(self._day)
        reward = -(fixed_cost.sum(axis=1) + self.trajectory.cost[:, :, self._day].sum(axis=1))
        return observation, reward, False, False, {}

    def units_in_system(self) -> IntArray:
        """Stock on hand, on docks and in transit, per episode, shape (E,)."""
        in_transit = self._arrivals[:, :, self._day + 1 :].sum(axis=(1, 2))
        return np.asarray(
            self._on_hand.sum(axis=1) + self._dock.sum(axis=1) + in_transit, dtype=np.int64
        )

    def _validated(self, orders: IntArray) -> IntArray:
        expected = (self.scenario.n_episodes, self.chain.n_stages)
        orders = np.asarray(orders)
        if orders.shape != expected:
            raise OrderShapeError(f"orders must have shape {expected}, got {orders.shape}")
        if (orders < 0).any():
            raise OrderShapeError("orders must be non-negative")
        return orders.astype(np.int64)

    def _place_orders(self, day: int, orders: IntArray, fixed_cost: FloatArray) -> None:
        for stage, delay in enumerate(self._order_delay):
            self._order_pipe[:, stage, day + delay] += orders[:, stage]
        self._on_order += orders
        self.trajectory.orders[:, :, day] = orders
        self.trajectory.cost[:, :, day] += fixed_cost

    def _simulate_day(self, day: int) -> Observation:
        arrived = self._arrivals[:, :, day]
        self._on_hand += arrived
        self._on_order -= arrived
        incoming = self._incoming_demand(day)
        self._fulfil(day, incoming)
        self._sail(day)
        self._record(day)
        return self._observation(day, incoming)

    def _incoming_demand(self, day: int) -> IntArray:
        incoming = np.empty_like(self._on_hand)
        incoming[:, 0] = self.scenario.demand[:, day]
        incoming[:, 1:] = self._order_pipe[:, :-1, day]
        return incoming

    def _fulfil(self, day: int, incoming: IntArray) -> None:
        required = self._backlog + incoming
        shipped = np.minimum(self._on_hand, required)
        served_new = np.clip(shipped[:, 0] - self._backlog[:, 0], 0, incoming[:, 0])
        self._on_hand -= shipped
        self._backlog = required - shipped
        self._dock[:, :-1] += shipped[:, 1:]
        supplier_shipment = self._order_pipe[:, -1, day]
        self._dock[:, -1] += supplier_shipment
        self.counters.supplied += supplier_shipment
        self.counters.delivered += shipped[:, 0]
        self.trajectory.served_from_stock[:, day] = served_new

    def _sail(self, day: int) -> None:
        for stage in np.flatnonzero(self.scenario.scheduled[:, day]):
            departs = ~self.scenario.cancelled[:, stage, day]
            load = np.where(departs, self._dock[:, stage], 0)
            arrival_day = day + self._transit[stage] + self.scenario.delay_days[:, stage, day]
            self._arrivals[self._episode_index, stage, arrival_day] += load
            self._dock[:, stage] -= load

    def _record(self, day: int) -> None:
        self.trajectory.demand[:, day] = self.scenario.demand[:, day]
        self.trajectory.on_hand[:, :, day] = self._on_hand
        self.trajectory.backlog[:, :, day] = self._backlog
        self.trajectory.cost[:, :, day] += (
            self.chain.holding * self._on_hand + self.chain.backorder * self._backlog
        )

    def _observation(self, day: int, incoming: IntArray | None = None) -> Observation:
        seen = incoming if incoming is not None else np.zeros_like(self._on_hand)
        return Observation(
            day=day,
            on_hand=self._on_hand.copy(),
            backlog=self._backlog.copy(),
            on_order=self._on_order.copy(),
            incoming=seen.copy(),
            pos_demand=self.scenario.demand[:, day].copy(),
        )


def _max_delay(scenario: Scenario) -> int:
    return int(scenario.delay_days.max()) if scenario.delay_days.size else 0
