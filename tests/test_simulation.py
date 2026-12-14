import numpy as np
import pytest
from builders import fixed_scenario, single_stage_chain
from hypothesis import given, settings
from hypothesis import strategies as st

from bullwhip_bench.chain import Route, build_chain
from bullwhip_bench.config import ChainKind, CostsConfig, DemandKind, RouteConfig, RoutesConfig
from bullwhip_bench.demand import daily_means
from bullwhip_bench.metrics import compute_metrics
from bullwhip_bench.scenario import draw_scenario
from bullwhip_bench.seeding import Purpose, episode_keys
from bullwhip_bench.simulation import OrderShapeError, SerialChainEnv

N_DAYS = 60


def chain_env(
    kind: ChainKind, n_episodes: int, n_days: int, seed: int, scale: float = 1.0
) -> SerialChainEnv:
    chain = build_chain(kind, RoutesConfig(), CostsConfig(), scale)
    means = daily_means(DemandKind.FLAT, np.ones(12), 20.0, 0, n_days)
    keys = episode_keys(seed, Purpose.EVALUATION, n_episodes)
    scenario = draw_scenario(chain, keys, means, start_weekday=0)
    return SerialChainEnv(chain, scenario, np.full(chain.n_stages, 100))


def double_insular_env(
    n_episodes: int, n_days: int, seed: int, scale: float = 1.0
) -> SerialChainEnv:
    return chain_env(ChainKind.DOUBLE_INSULAR, n_episodes, n_days, seed, scale)


@settings(max_examples=40, deadline=None)
@given(
    seed=st.integers(0, 2**16),
    scale=st.sampled_from([0.0, 1.0, 5.0]),
    order_seed=st.integers(0, 2**16),
)
def test_units_are_conserved(seed: int, scale: float, order_seed: int) -> None:
    env = double_insular_env(n_episodes=3, n_days=N_DAYS, seed=seed, scale=scale)
    rng = np.random.default_rng(order_seed)
    env.reset()
    for _ in range(N_DAYS - 1):
        env.step(rng.integers(0, 60, size=(3, 3)))
        counters = env.counters
        expected = counters.initial + counters.supplied - counters.delivered
        np.testing.assert_array_equal(env.units_in_system(), expected)


def weekly_sailing_env(cancel_first_sailing: bool) -> SerialChainEnv:
    route = RouteConfig(sailing_weekdays=(2,), transit_days=1, order_delay_days=1)
    chain = single_stage_chain(route)
    n_days = 21
    scheduled = np.isin(np.arange(n_days) % 7, [2])[None, :]
    cancelled = np.zeros((1, 1, n_days), dtype=bool)
    cancelled[0, 0, 2] = cancel_first_sailing
    scenario = fixed_scenario(np.zeros((1, n_days)), scheduled, cancelled)
    return SerialChainEnv(chain, scenario, np.array([0]))


@pytest.mark.parametrize(("cancel", "arrival_day"), [(False, 3), (True, 10)])
def test_goods_move_only_on_sailings(cancel: bool, arrival_day: int) -> None:
    env = weekly_sailing_env(cancel_first_sailing=cancel)
    env.reset()
    on_hand = []
    for day in range(env.n_days - 1):
        observation, *_ = env.step(np.array([[10 if day == 0 else 0]]))
        on_hand.append(int(observation.on_hand[0, 0]))

    first_stocked_day = 1 + next(i for i, units in enumerate(on_hand) if units > 0)
    assert first_stocked_day == arrival_day
    assert on_hand[-1] == 10


def test_chains_share_demand_and_mainland_draws() -> None:
    keys = episode_keys(11, Purpose.EVALUATION, 4)
    means = daily_means(DemandKind.FLAT, np.ones(12), 20.0, 0, N_DAYS)
    scenarios = {
        kind: draw_scenario(build_chain(kind, RoutesConfig(), CostsConfig(), 2.0), keys, means, 0)
        for kind in ChainKind
    }
    double, control = scenarios[ChainKind.DOUBLE_INSULAR], scenarios[ChainKind.CONTROL]
    land = scenarios[ChainKind.LAND_CONTROL]

    for other in (control, land):
        np.testing.assert_array_equal(double.demand, other.demand)
        np.testing.assert_array_equal(double.cancelled[:, -1], other.cancelled[:, -1])
        np.testing.assert_array_equal(double.delay_days[:, -1], other.delay_days[:, -1])
        np.testing.assert_array_equal(double.delay_days[:, 0], other.delay_days[:, 0])
    assert double.cancelled[:, 1].any()
    assert not land.cancelled[:, 1].any()


def test_land_control_matches_the_double_insular_stages() -> None:
    routes, costs = RoutesConfig(), CostsConfig()
    double = build_chain(ChainKind.DOUBLE_INSULAR, routes, costs, 1.0)
    land = build_chain(ChainKind.LAND_CONTROL, routes, costs, 1.0)
    env = chain_env(ChainKind.LAND_CONTROL, n_episodes=2, n_days=N_DAYS, seed=1)

    assert land.roles == double.roles
    assert [link.route for link in land.links] == [
        Route.LOCAL_TRUCK,
        Route.LAND_TRUNK,
        Route.MAINLAND,
    ]
    np.testing.assert_array_equal(land.holding, double.holding)
    np.testing.assert_array_equal(land.fixed_order, double.fixed_order)
    assert land.crosses_islands is False
    assert double.crosses_islands is True
    assert env.scenario.cancelled.shape == (2, 3, N_DAYS)
    observation, _ = env.reset()
    assert observation.on_hand.shape == (2, 3)


def test_land_leg_delivers_after_its_configured_lead_time() -> None:
    chain = build_chain(ChainKind.LAND_CONTROL, RoutesConfig(), CostsConfig(), 0.0)
    n_days = 10
    scenario = fixed_scenario(np.zeros((1, n_days)), np.ones((chain.n_stages, n_days)))
    env = SerialChainEnv(chain, scenario, np.array([0, 0, 50]))
    env.reset()
    distributor_on_hand = []
    for day in range(n_days - 1):
        orders = np.array([[0, 10 if day == 0 else 0, 0]])
        observation, *_ = env.step(orders)
        distributor_on_hand.append(int(observation.on_hand[0, 1]))

    first_stocked_day = 1 + next(i for i, units in enumerate(distributor_on_hand) if units > 0)
    assert first_stocked_day == chain.lead_time_days(1) == 2


def test_land_control_is_deterministic_under_a_seed() -> None:
    first, second = (chain_env(ChainKind.LAND_CONTROL, 2, N_DAYS, seed=8) for _ in range(2))
    rollout_pass_through(first)
    rollout_pass_through(second)

    np.testing.assert_array_equal(first.trajectory.orders, second.trajectory.orders)
    np.testing.assert_array_equal(first.trajectory.on_hand, second.trajectory.on_hand)


def rollout_pass_through(env: SerialChainEnv) -> None:
    observation, _ = env.reset()
    truncated = False
    while not truncated:
        observation, _, _, truncated, _ = env.step(observation.incoming)


def test_pass_through_policy_has_unit_bullwhip() -> None:
    env = double_insular_env(n_episodes=4, n_days=400, seed=3)
    rollout_pass_through(env)

    metrics = compute_metrics(env.trajectory, warmup_days=20)

    np.testing.assert_allclose(metrics.bullwhip[:, 0], 1.0)
    np.testing.assert_allclose(metrics.bullwhip[:, 1:], 1.0, rtol=0.03)


def test_same_seed_gives_identical_trajectories() -> None:
    first, second = (double_insular_env(2, N_DAYS, seed=5) for _ in range(2))
    rollout_pass_through(first)
    rollout_pass_through(second)

    np.testing.assert_array_equal(first.trajectory.orders, second.trajectory.orders)
    np.testing.assert_array_equal(first.trajectory.cost, second.trajectory.cost)


def test_metrics_match_hand_computed_values() -> None:
    route = RouteConfig(sailing_weekdays=tuple(range(7)), transit_days=1)
    chain = single_stage_chain(route, holding=1.0, backorder=10.0)
    demand = np.array([[2, 4, 3, 1]])
    env = SerialChainEnv(chain, fixed_scenario(demand, np.ones((1, 4))), np.array([5]))
    env.reset()
    for order in (6, 0, 0):
        env.step(np.array([[order]]))

    metrics = compute_metrics(env.trajectory, warmup_days=0)

    assert env.trajectory.on_hand[0, 0].tolist() == [3, 0, 2, 1]
    assert env.trajectory.backlog[0, 0].tolist() == [0, 1, 0, 0]
    assert metrics.total_cost[0] == pytest.approx(3 + 10 + 2 + 1)
    assert metrics.stockout_days[0, 0] == 1
    assert metrics.orders_placed[0, 0] == 1
    assert metrics.fill_rate[0] == pytest.approx((2 + 3 + 3 + 1) / 10)
    expected_bullwhip = np.var([6, 0, 0, 0], ddof=1) / np.var([2, 4, 3, 1], ddof=1)
    assert metrics.bullwhip[0, 0] == pytest.approx(expected_bullwhip)


def test_step_rejects_bad_orders() -> None:
    env = double_insular_env(1, 10, seed=0)
    with pytest.raises(OrderShapeError, match="shape"):
        env.step(np.zeros((2, 3), dtype=np.int64))
    with pytest.raises(OrderShapeError, match="non-negative"):
        env.step(np.array([[-1, 0, 0]]))
