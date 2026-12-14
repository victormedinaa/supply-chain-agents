from builders import flat_bench, single_stage_chain
from scipy import stats

from bullwhip_bench.config import RouteConfig, TuningConfig
from bullwhip_bench.policies.registry import REGISTRY
from bullwhip_bench.tuning import tune

DAILY = tuple(range(7))
MEAN = 5.0


def test_tuned_base_stock_matches_critical_ratio_quantile() -> None:
    holding, backorder, order_delay, transit = 1.0, 9.0, 1, 2
    route = RouteConfig(sailing_weekdays=DAILY, transit_days=transit, order_delay_days=order_delay)
    chain = single_stage_chain(route, holding=holding, backorder=backorder)
    bench = flat_bench(chain, n_episodes=60, n_days=400, mean=MEAN, seed=0)

    result = tune(
        REGISTRY["base_stock"], bench, TuningConfig(rounds=4, candidates_per_coordinate=9)
    )

    critical_ratio = backorder / (backorder + holding)
    optimal = stats.poisson.ppf(critical_ratio, MEAN * (order_delay + transit))
    assert abs(result.parameters[0] - optimal) <= 1
    assert result.episodes_simulated == 4 * 9 * 60


def test_reorder_point_policy_beats_base_stock_under_fixed_cost() -> None:
    route = RouteConfig(sailing_weekdays=DAILY, transit_days=1)
    chain = single_stage_chain(route, holding=0.2, backorder=5.0, fixed_order=40.0)
    bench = flat_bench(chain, n_episodes=30, n_days=300, mean=MEAN, seed=1)
    config = TuningConfig(rounds=4, candidates_per_coordinate=9)

    base_stock = tune(REGISTRY["base_stock"], bench, config)
    reorder = tune(REGISTRY["s_S"], bench, config)

    assert reorder.mean_cost < 0.9 * base_stock.mean_cost


def test_periodic_base_stock_is_not_worse_than_daily_on_a_twice_weekly_leg() -> None:
    route = RouteConfig(sailing_weekdays=(1, 5), transit_days=2)
    chain = single_stage_chain(route, holding=0.5, backorder=5.0, fixed_order=10.0)
    bench = flat_bench(chain, n_episodes=30, n_days=300, mean=MEAN, seed=3)
    config = TuningConfig(rounds=4, candidates_per_coordinate=9)

    daily = tune(REGISTRY["base_stock"], bench, config)
    periodic = tune(REGISTRY["periodic_base_stock"], bench, config)

    assert periodic.mean_cost < daily.mean_cost
