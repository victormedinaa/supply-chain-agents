"""Daily retail demand with a monthly tourism index.

The index comes from monthly tourist arrivals (ISTAC indicator ``TURISTAS``):
each calendar month's mean over the available years divided by the mean over
all months, so the index averages 1 across months.
"""

import csv
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import numpy.typing as npt

from bullwhip_bench.config import DemandKind
from bullwhip_bench.seeding import EpisodeKey, Stream

MONTH_LENGTHS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
DAYS_PER_YEAR = sum(MONTH_LENGTHS)
MONTHS = 12
MONTH_OF_DAY = np.repeat(np.arange(MONTHS), MONTH_LENGTHS)

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]


class SeasonalityError(ValueError):
    """Raised when a seasonality file is missing or malformed."""


def read_monthly_series(path: Path) -> dict[str, float]:
    """Read a ``month,tourists`` CSV with months as ``YYYY-MM``.

    Raises
    ------
    SeasonalityError
        If the file is missing, has other columns, or has non-positive values.
    """
    if not path.is_file():
        raise SeasonalityError(f"seasonality file not found: {path}")
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows or set(rows[0]) != {"month", "tourists"}:
        raise SeasonalityError(f"{path} must have exactly the columns month,tourists")
    series = {row["month"]: float(row["tourists"]) for row in rows}
    if min(series.values()) <= 0:
        raise SeasonalityError(f"{path} contains non-positive tourist counts")
    return series


def monthly_index(series: dict[str, float]) -> FloatArray:
    """Seasonal index per calendar month, shape (12,), mean 1.

    Raises
    ------
    SeasonalityError
        If some calendar month has no observation.
    """
    by_month: list[list[float]] = [[] for _ in range(MONTHS)]
    for month, value in series.items():
        by_month[int(month[5:7]) - 1].append(value)
    if any(not values for values in by_month):
        raise SeasonalityError("the series must cover all twelve calendar months")
    means = np.array([np.mean(values) for values in by_month])
    return np.asarray(means / means.mean(), dtype=np.float64)


def daily_means(
    kind: DemandKind,
    index: FloatArray,
    base_mean: float,
    first_day_of_year: int,
    n_days: int,
) -> FloatArray:
    """Expected demand for each simulated day, shape (n_days,)."""
    if kind is DemandKind.FLAT:
        return np.full(n_days, base_mean)
    day_of_year = (first_day_of_year + np.arange(n_days)) % DAYS_PER_YEAR
    return np.asarray(base_mean * index[MONTH_OF_DAY[day_of_year]], dtype=np.float64)


def draw_demand(keys: Sequence[EpisodeKey], means: FloatArray) -> IntArray:
    """Poisson demand per episode and day, shape (len(keys), len(means))."""
    rows = [key.rng(Stream.DEMAND).poisson(means) for key in keys]
    return np.asarray(np.stack(rows), dtype=np.int64)
