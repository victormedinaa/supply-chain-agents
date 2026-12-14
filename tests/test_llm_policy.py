from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest
from builders import flat_bench

from bullwhip_bench.chain import build_chain
from bullwhip_bench.config import ChainKind, CostsConfig, LLMConfig, RoutesConfig
from bullwhip_bench.llm.chat import ChatModel, ChatReply, ChatRequest
from bullwhip_bench.llm.replay import CachedChat, ReplayCache
from bullwhip_bench.llm.stub import StubChat
from bullwhip_bench.policies.classical import BaseStock, InformationRegime
from bullwhip_bench.policies.llm import AgentSetup, Geography, LLMPolicy, parse_order

FIXED_NOW = datetime(2026, 12, 14, tzinfo=UTC)


def llm_bench_and_policy(
    chat: ChatModel,
    regime: InformationRegime = InformationRegime.LOCAL,
    kind: ChainKind = ChainKind.DOUBLE_INSULAR,
):
    chain = build_chain(kind, RoutesConfig(), CostsConfig(), 1.0)
    bench = flat_bench(chain, n_episodes=1, n_days=40, mean=5.0, seed=4)
    levels = np.tile(np.array([20.0, 25.0, 40.0]), (1, 1))
    setup = AgentSetup(LLMConfig(), regime, Geography("Gran Canaria", "Fuerteventura"), 0)
    policy = LLMPolicy(bench.context, chat, setup, BaseStock(bench.context, levels))
    return bench, policy


def test_replayed_run_reproduces_the_recorded_trajectory(tmp_path: Path) -> None:
    path = tmp_path / "cache.jsonl"
    recorder = CachedChat(ReplayCache(path), "v1", StubChat(invalid_every=5), lambda: FIXED_NOW)
    bench, policy = llm_bench_and_policy(recorder)
    recorded, _ = bench.simulate(policy)

    replayer = CachedChat(ReplayCache(path), "v1", None, lambda: FIXED_NOW)
    bench, policy = llm_bench_and_policy(replayer, InformationRegime.LOCAL)
    replayed, _ = bench.simulate(policy)

    np.testing.assert_array_equal(recorded.orders, replayed.orders)
    assert replayer.hits == recorder.misses == 40 * 3


def test_invalid_replies_fall_back_and_are_counted() -> None:
    bench, policy = llm_bench_and_policy(StubChat(invalid_every=4))

    bench.simulate(policy)

    assert policy.usage.decisions[0] == 40 * 3
    assert policy.usage.fallbacks[0] == 40 * 3 // 4


def test_shared_regime_shows_retail_demand_in_prompts() -> None:
    users: list[str] = []
    stub = StubChat()

    class Recording:
        def complete(self, request: ChatRequest) -> ChatReply:
            users.append(request.user)
            return stub.complete(request)

    bench, policy = llm_bench_and_policy(Recording(), InformationRegime.SHARED_POS)
    bench.simulate(policy)

    assert all("Retail customer demand" in user for user in users)


@pytest.mark.parametrize(
    ("kind", "retail_island"),
    [(ChainKind.DOUBLE_INSULAR, "Fuerteventura"), (ChainKind.LAND_CONTROL, "Gran Canaria")],
)
def test_prompts_place_the_retailer_on_the_right_island(
    kind: ChainKind, retail_island: str
) -> None:
    _, policy = llm_bench_and_policy(StubChat(), kind=kind)

    assert {brief.retail_island for brief in policy.briefs} == {retail_island}


@pytest.mark.parametrize(
    ("text", "expected"),
    [('{"order": 12}', 12), ('{"order": -1}', None), ('{"order": 999}', None), ("12", None)],
)
def test_parse_order_validates_shape_and_bounds(text: str, expected: int | None) -> None:
    assert parse_order(text, max_order=100) == expected
