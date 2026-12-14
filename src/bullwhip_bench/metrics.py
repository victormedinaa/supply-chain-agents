"""Episode metrics computed after the warm-up window."""

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from bullwhip_bench.simulation import Trajectory

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]


@dataclass(frozen=True)
class BatchMetrics:
    """Per-episode metrics; stage arrays have shape (E, n), others (E,).

    Attributes
    ----------
    total_cost
        Holding, backorder and fixed order costs summed over stages and days.
    bullwhip
        ``Var(orders of stage i) / Var(customer demand)`` (Lee et al. 1997),
        sample variances over the measured days.
    stockout_days
        Days on which the stage ends with a positive backlog.
    fill_rate
        Share of customer demand served from stock on the day it occurs.
    orders_placed
        Days on which the stage placed a positive order, each charged its fixed order cost.
    """

    total_cost: FloatArray
    bullwhip: FloatArray
    stockout_days: IntArray
    fill_rate: FloatArray
    orders_placed: IntArray


def compute_metrics(trajectory: Trajectory, warmup_days: int) -> BatchMetrics:
    """Metrics over days ``warmup_days`` to the end of the trajectory.

    Raises
    ------
    ValueError
        If fewer than two days remain after the warm-up.
    """
    window = slice(warmup_days, None)
    demand = trajectory.demand[:, window].astype(np.float64)
    if demand.shape[1] < 2:  # noqa: PLR2004
        raise ValueError("need at least two measured days after the warm-up")
    demand_variance = demand.var(axis=1, ddof=1)
    order_variance = trajectory.orders[:, :, window].astype(np.float64).var(axis=2, ddof=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        bullwhip = order_variance / demand_variance[:, None]
        fill_rate = trajectory.served_from_stock[:, window].sum(axis=1) / demand.sum(axis=1)
    stockouts = trajectory.backlog[:, :, window] > 0
    placed = trajectory.orders[:, :, window] > 0
    return BatchMetrics(
        total_cost=trajectory.cost[:, :, window].sum(axis=(1, 2)),
        bullwhip=np.asarray(bullwhip, dtype=np.float64),
        stockout_days=np.asarray(stockouts.sum(axis=2), dtype=np.int64),
        fill_rate=np.asarray(fill_rate, dtype=np.float64),
        orders_placed=np.asarray(placed.sum(axis=2), dtype=np.int64),
    )
