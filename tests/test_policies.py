from pathlib import Path

import numpy as np
import pytest
from builders import flat_bench

from bullwhip_bench.chain import build_chain
from bullwhip_bench.config import ChainKind, CostsConfig, RoutesConfig
from bullwhip_bench.policies.registry import REGISTRY, UnknownPolicyError, resolve_policy

MEAN = 5.0


def double_insular_bench(n_episodes: int = 3, n_days: int = 120):
    chain = build_chain(ChainKind.DOUBLE_INSULAR, RoutesConfig(), CostsConfig(), 1.0)
    return flat_bench(chain, n_episodes, n_days, MEAN, seed=2)


def default_parameters(name: str, n_episodes: int, bench) -> np.ndarray:
    spec = REGISTRY[name]
    if spec.starting_point is None:
        return np.zeros((n_episodes, 0))
    return np.tile(spec.starting_point(bench.context), (n_episodes, 1))


@pytest.mark.parametrize("name", sorted(REGISTRY))
def test_every_policy_honours_the_contract(name: str) -> None:
    bench = double_insular_bench()
    policy = REGISTRY[name].build(bench.context, default_parameters(name, 3, bench))

    first, _ = bench.simulate(policy)
    second, _ = bench.simulate(policy)

    assert first.orders.dtype == np.int64
    assert first.orders.min() >= 0
    assert first.orders.max() <= bench.context.max_order
    np.testing.assert_array_equal(first.orders, second.orders)


def test_sterman_heuristic_amplifies_orders_upstream() -> None:
    bench = double_insular_bench(n_episodes=10, n_days=400)
    _, metrics = bench.simulate(REGISTRY["sterman"].build(bench.context, np.zeros((10, 0))))

    assert np.median(metrics.bullwhip[:, -1]) > 2.0


def test_external_policy_loads_by_import_path() -> None:
    spec = resolve_policy("external_policy:OrderWhatArrives")
    bench = double_insular_bench()

    _, metrics = bench.simulate(spec.build(bench.context, np.zeros((3, 0))))

    np.testing.assert_allclose(metrics.bullwhip[:, 0], 1.0)
    assert not spec.tunable


@pytest.mark.parametrize(
    ("name", "message"),
    [
        ("no_such_policy", "registered"),
        ("external_policy:Missing", "cannot import"),
        ("external_policy:NotAPolicy", "reset and decide"),
    ],
)
def test_unknown_policies_are_rejected(name: str, message: str) -> None:
    with pytest.raises(UnknownPolicyError, match=message):
        resolve_policy(name)


def test_external_policy_loads_from_a_file_path() -> None:
    path = Path(__file__).resolve().parent.parent / "examples" / "order_what_arrives.py"

    spec = resolve_policy(f"{path}:OrderWhatArrives")

    assert spec.name.endswith(":OrderWhatArrives")
    assert not spec.tunable
