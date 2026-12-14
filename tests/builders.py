import numpy as np

from bullwhip_bench.chain import ChainSpec, Link, Role, Route
from bullwhip_bench.config import DemandKind, RouteConfig
from bullwhip_bench.demand import daily_means
from bullwhip_bench.policies.protocol import PolicyContext
from bullwhip_bench.rollout import Bench, initial_on_hand
from bullwhip_bench.scenario import Scenario, draw_scenario
from bullwhip_bench.seeding import Purpose, episode_keys


def single_stage_chain(
    route: RouteConfig, holding: float = 1.0, backorder: float = 9.0, fixed_order: float = 0.0
) -> ChainSpec:
    return ChainSpec(
        roles=(Role.RETAILER,),
        links=(Link(Route.LOCAL_TRUCK, route),),
        holding=np.array([holding]),
        backorder=np.array([backorder]),
        fixed_order=np.array([fixed_order]),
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


def flat_bench(chain: ChainSpec, n_episodes: int, n_days: int, mean: float, seed: int) -> Bench:
    means = daily_means(DemandKind.FLAT, np.ones(12), mean, 0, n_days)
    scenario = draw_scenario(chain, episode_keys(seed, Purpose.TUNING, n_episodes), means, 0)
    context = PolicyContext(
        chain=chain, mean_demand=mean, max_order=int(20 * mean), seed=seed, start_weekday=0
    )
    return Bench(context, scenario, initial_on_hand(context, 5.0), warmup_days=28)
