from pathlib import Path

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from bullwhip_bench.config import DemandKind, RouteConfig
from bullwhip_bench.demand import (
    SeasonalityError,
    daily_means,
    draw_demand,
    monthly_index,
    read_monthly_series,
)
from bullwhip_bench.sailings import draw_sailings, sailing_days, scale_reliability
from bullwhip_bench.seeding import Purpose, Stream, episode_keys

SERIES = {f"{year}-{month:02d}": float(month) for year in (2024, 2025) for month in range(1, 13)}


def test_monthly_index_averages_one_and_keeps_shape() -> None:
    index = monthly_index(SERIES)

    assert index.mean() == pytest.approx(1.0)
    assert index[11] / index[0] == pytest.approx(12.0)


def test_monthly_index_needs_every_month() -> None:
    with pytest.raises(SeasonalityError, match="twelve"):
        monthly_index({"2024-01": 1.0})


def test_daily_means_follow_calendar_months() -> None:
    index = np.arange(1.0, 13.0)
    means = daily_means(DemandKind.SEASONAL, index, 10.0, first_day_of_year=30, n_days=3)

    assert means.tolist() == [10.0, 20.0, 20.0]


def test_flat_demand_ignores_the_index() -> None:
    means = daily_means(DemandKind.FLAT, np.arange(1.0, 13.0), 7.0, 0, 5)

    assert means.tolist() == [7.0] * 5


def test_read_rejects_wrong_columns(tmp_path: Path) -> None:
    path = tmp_path / "bad.csv"
    path.write_text("date,value\n2024-01,1\n", encoding="utf-8")

    with pytest.raises(SeasonalityError, match="columns"):
        read_monthly_series(path)


def test_demand_streams_are_independent_of_batch_composition() -> None:
    keys = episode_keys(1, Purpose.EVALUATION, 3)
    means = np.full(20, 5.0)

    together = draw_demand(keys, means)
    alone = draw_demand(keys[2:], means)

    np.testing.assert_array_equal(together[2], alone[0])


def test_tuning_and_evaluation_streams_differ() -> None:
    means = np.full(50, 5.0)
    tuning = draw_demand(episode_keys(1, Purpose.TUNING, 1), means)
    evaluation = draw_demand(episode_keys(1, Purpose.EVALUATION, 1), means)

    assert not np.array_equal(tuning, evaluation)


def test_sailing_days_follow_weekdays() -> None:
    scheduled = sailing_days((1, 5), start_weekday=0, n_days=8)

    assert np.flatnonzero(scheduled).tolist() == [1, 5]


@given(scale=st.floats(0.0, 10.0), larger=st.floats(0.0, 10.0))
def test_cancellations_grow_monotonically_with_scale(scale: float, larger: float) -> None:
    low, high = sorted((scale, larger))
    route = RouteConfig(
        sailing_weekdays=(0,), transit_days=1, cancellation_probability=0.05, delay_probability=0.1
    )
    keys = episode_keys(4, Purpose.EVALUATION, 2)

    draws_low = draw_sailings(keys, Stream.MAINLAND, scale_reliability(route, low), 100)
    draws_high = draw_sailings(keys, Stream.MAINLAND, scale_reliability(route, high), 100)

    assert not (draws_low.cancelled & ~draws_high.cancelled).any()
    assert not ((draws_low.delay_days > 0) & (draws_high.delay_days == 0)).any()


def test_zero_scale_means_perfect_reliability() -> None:
    route = RouteConfig(
        sailing_weekdays=(0,), transit_days=1, cancellation_probability=0.5, delay_probability=0.5
    )
    draws = draw_sailings(
        episode_keys(0, Purpose.EVALUATION, 2),
        Stream.INTER_ISLAND,
        scale_reliability(route, 0.0),
        50,
    )

    assert not draws.cancelled.any()
    assert not draws.delay_days.any()
