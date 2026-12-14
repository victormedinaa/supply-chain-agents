"""Paired comparisons: Wilcoxon signed-rank, rank-biserial effect size, bootstrap CI.

SciPy's ``wilcoxon`` reports no effect size, so the matched-pairs
rank-biserial correlation (Kerby 2014) is computed here: with zero
differences dropped and the absolute differences ranked (ties averaged),
``r = (R+ - R-) / (R+ + R-)``. The confidence interval is for the median
paired difference, BCa by default and percentile when BCa is undefined, as
with constant differences.
"""

import warnings
from dataclasses import dataclass
from typing import Literal

import numpy as np
import numpy.typing as npt
from scipy import stats

FloatArray = npt.NDArray[np.float64]
BOOTSTRAP_RESAMPLES = 9999
CONFIDENCE_LEVEL = 0.95


@dataclass(frozen=True)
class PairedComparison:
    """Summary of ``first - second`` over matched pairs.

    Attributes
    ----------
    n_pairs
        Number of pairs, zeros included.
    p_value
        Two-sided Wilcoxon signed-rank p-value; 1 when every difference is zero.
    rank_biserial
        Matched-pairs rank-biserial correlation in [-1, 1]; positive when
        ``first`` tends to be larger.
    """

    n_pairs: int
    mean_first: float
    mean_second: float
    median_difference: float
    ci_low: float
    ci_high: float
    ci_method: Literal["BCa", "percentile"]
    p_value: float
    rank_biserial: float


def rank_biserial(differences: FloatArray) -> float:
    """Matched-pairs rank-biserial correlation; 0 when every difference is zero."""
    nonzero = differences[differences != 0]
    if nonzero.size == 0:
        return 0.0
    ranks = stats.rankdata(np.abs(nonzero))
    positive, negative = ranks[nonzero > 0].sum(), ranks[nonzero < 0].sum()
    return float((positive - negative) / (positive + negative))


def median_ci(
    differences: FloatArray, rng: np.random.Generator
) -> tuple[float, float, Literal["BCa", "percentile"]]:
    """95 % bootstrap CI of the median difference, BCa with percentile fallback."""
    for method in ("BCa", "percentile"):
        with warnings.catch_warnings(), np.errstate(divide="ignore", invalid="ignore"):
            warnings.simplefilter("ignore", stats.DegenerateDataWarning)
            interval = stats.bootstrap(
                (differences,),
                np.median,
                confidence_level=CONFIDENCE_LEVEL,
                n_resamples=BOOTSTRAP_RESAMPLES,
                method=method,
                rng=rng,
            ).confidence_interval
        if np.isfinite(interval.low) and np.isfinite(interval.high):
            return float(interval.low), float(interval.high), method
    median = float(np.median(differences))
    return median, median, "percentile"


def paired_comparison(
    first: FloatArray, second: FloatArray, rng: np.random.Generator
) -> PairedComparison:
    """Compare two matched samples.

    Raises
    ------
    ValueError
        If the samples differ in length or have fewer than two pairs.
    """
    if first.shape != second.shape or first.size < 2:  # noqa: PLR2004
        raise ValueError("need two matched samples of equal length with at least two pairs")
    differences = np.asarray(first - second, dtype=np.float64)
    low, high, method = median_ci(differences, rng)
    p_value = 1.0
    if np.any(differences != 0):
        p_value = float(stats.wilcoxon(differences, zero_method="wilcox").pvalue)
    return PairedComparison(
        n_pairs=int(first.size),
        mean_first=float(first.mean()),
        mean_second=float(second.mean()),
        median_difference=float(np.median(differences)),
        ci_low=low,
        ci_high=high,
        ci_method=method,
        p_value=p_value,
        rank_biserial=rank_biserial(differences),
    )
