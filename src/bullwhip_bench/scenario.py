"""Exogenous randomness of a batch of episodes, drawn before simulation."""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from bullwhip_bench.chain import ChainSpec
from bullwhip_bench.demand import draw_demand
from bullwhip_bench.sailings import draw_sailings, sailing_days
from bullwhip_bench.seeding import EpisodeKey

BoolArray = npt.NDArray[np.bool_]
IntArray = npt.NDArray[np.int64]
FloatArray = npt.NDArray[np.float64]


@dataclass(frozen=True)
class Scenario:
    """Demand and sailing outcomes for E episodes, n stages and T days.

    Attributes
    ----------
    demand
        Retail demand, shape (E, T).
    scheduled
        Whether link ``j`` has a sailing on day ``t``, shape (n, T).
    cancelled
        Whether that sailing is cancelled, shape (E, n, T).
    delay_days
        Extra transit days of that sailing, shape (E, n, T).
    """

    demand: IntArray
    scheduled: BoolArray
    cancelled: BoolArray
    delay_days: IntArray

    @property
    def n_episodes(self) -> int:
        """Number of episodes E."""
        return int(self.demand.shape[0])

    @property
    def n_days(self) -> int:
        """Number of simulated days T."""
        return int(self.demand.shape[1])

    def first(self, count: int) -> "Scenario":
        """The first ``count`` episodes."""
        return Scenario(
            demand=self.demand[:count],
            scheduled=self.scheduled,
            cancelled=self.cancelled[:count],
            delay_days=self.delay_days[:count],
        )

    def repeat(self, times: int) -> "Scenario":
        """Tile the episodes ``times`` times along the episode axis.

        Used to evaluate several parameter candidates on the same episodes in one batch.
        """
        return Scenario(
            demand=np.tile(self.demand, (times, 1)),
            scheduled=self.scheduled,
            cancelled=np.tile(self.cancelled, (times, 1, 1)),
            delay_days=np.tile(self.delay_days, (times, 1, 1)),
        )


def draw_scenario(
    chain: ChainSpec, keys: Sequence[EpisodeKey], means: FloatArray, start_weekday: int
) -> Scenario:
    """Draw demand and every leg's sailing outcomes for the given episodes."""
    n_days = len(means)
    draws = [draw_sailings(keys, link.route.stream, link.config, n_days) for link in chain.links]
    return Scenario(
        demand=draw_demand(keys, means),
        scheduled=np.stack(
            [
                sailing_days(link.config.sailing_weekdays, start_weekday, n_days)
                for link in chain.links
            ]
        ),
        cancelled=np.stack([draw.cancelled for draw in draws], axis=1),
        delay_days=np.stack([draw.delay_days for draw in draws], axis=1),
    )
