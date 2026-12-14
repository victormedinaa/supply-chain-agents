"""Sailing calendars and per-sailing cancellation and delay draws.

Draws are made for every day of a route's stream whether or not a sailing is
scheduled, and with the same uniform variates whatever the probabilities. So
the same episode key gives the same draws in both chains and at every
reliability scale (common random numbers).
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from bullwhip_bench.config import RouteConfig
from bullwhip_bench.seeding import EpisodeKey, Stream

DAYS_PER_WEEK = 7

BoolArray = npt.NDArray[np.bool_]
IntArray = npt.NDArray[np.int64]


@dataclass(frozen=True)
class SailingDraws:
    """Outcome of every potential sailing of one route.

    Attributes
    ----------
    cancelled
        Shape (episodes, days); a cancelled sailing leaves its load on the dock.
    delay_days
        Shape (episodes, days); extra transit days of a departing sailing.
    """

    cancelled: BoolArray
    delay_days: IntArray


def sailing_days(weekdays: Sequence[int], start_weekday: int, n_days: int) -> BoolArray:
    """Whether a sailing is scheduled on each day, shape (n_days,)."""
    weekday = (start_weekday + np.arange(n_days)) % DAYS_PER_WEEK
    return np.isin(weekday, list(weekdays))


def scale_reliability(route: RouteConfig, scale: float) -> RouteConfig:
    """Multiply cancellation and delay probabilities by ``scale``, capped at 1."""
    return route.model_copy(
        update={
            "cancellation_probability": min(1.0, route.cancellation_probability * scale),
            "delay_probability": min(1.0, route.delay_probability * scale),
        }
    )


def draw_sailings(
    keys: Sequence[EpisodeKey], stream: Stream, route: RouteConfig, n_days: int
) -> SailingDraws:
    """Cancellation and delay outcomes for each episode and day."""
    cancelled, delays = [], []
    for key in keys:
        rng = key.rng(stream)
        cancel_u = rng.random(n_days)
        delay_u = rng.random(n_days)
        magnitude = rng.integers(1, route.max_delay_days + 1, size=n_days)
        cancelled.append(cancel_u < route.cancellation_probability)
        delays.append(np.where(delay_u < route.delay_probability, magnitude, 0))
    return SailingDraws(
        cancelled=np.stack(cancelled), delay_days=np.asarray(np.stack(delays), dtype=np.int64)
    )
