import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from bullwhip_bench.statistics import paired_comparison, rank_biserial


def test_rank_biserial_matches_hand_computation() -> None:
    differences = np.array([1.0, -2.0, 3.0, 4.0, 0.0])

    assert rank_biserial(differences) == pytest.approx((8 - 2) / 10)


def test_wilcoxon_matches_exact_hand_computed_p_value() -> None:
    first = np.array([11.0, 8.0, 13.0, 14.0])
    second = np.array([10.0, 10.0, 10.0, 10.0])

    result = paired_comparison(first, second, np.random.default_rng(0))

    assert result.p_value == pytest.approx(6 / 16)
    assert result.rank_biserial == pytest.approx(0.6)
    assert result.median_difference == pytest.approx(2.0)


def test_constant_differences_fall_back_to_percentile() -> None:
    result = paired_comparison(np.full(6, 3.0), np.zeros(6), np.random.default_rng(0))

    assert result.ci_method == "percentile"
    assert (result.ci_low, result.ci_high) == (3.0, 3.0)
    assert result.p_value < 0.05


def test_identical_samples_have_no_effect() -> None:
    sample = np.arange(5.0)
    result = paired_comparison(sample, sample, np.random.default_rng(0))

    assert (result.p_value, result.rank_biserial, result.median_difference) == (1.0, 0.0, 0.0)


@given(st.lists(st.floats(-100, 100, allow_nan=False), min_size=1, max_size=30))
def test_rank_biserial_is_bounded_and_antisymmetric(values: list[float]) -> None:
    differences = np.array(values)

    effect = rank_biserial(differences)

    assert -1.0 <= effect <= 1.0
    assert rank_biserial(-differences) == pytest.approx(-effect)


def test_mismatched_samples_are_rejected() -> None:
    with pytest.raises(ValueError, match="matched"):
        paired_comparison(np.zeros(3), np.zeros(4), np.random.default_rng(0))
