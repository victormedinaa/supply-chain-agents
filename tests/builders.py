import numpy as np

from bullwhip_bench.chain import ChainSpec, Link, Role, Route
from bullwhip_bench.config import RouteConfig
from bullwhip_bench.scenario import Scenario


def single_stage_chain(
    route: RouteConfig, holding: float = 1.0, backorder: float = 9.0
) -> ChainSpec:
    return ChainSpec(
        roles=(Role.RETAILER,),
        links=(Link(Route.LOCAL_TRUCK, route),),
        holding=np.array([holding]),
        backorder=np.array([backorder]),
        fixed_order=np.array([0.0]),
    )


def fixed_scenario(
    demand: np.ndarray, scheduled: np.ndarray, cancelled: np.ndarray | None = None
) -> Scenario:
    n_episodes, n_days = demand.shape
    n_stages = scheduled.shape[0]
    shape = (n_episodes, n_stages, n_days)
    return Scenario(
        demand=demand.astype(np.int64),
        scheduled=scheduled.astype(bool),
        cancelled=np.zeros(shape, dtype=bool) if cancelled is None else cancelled,
        delay_days=np.zeros(shape, dtype=np.int64),
    )
