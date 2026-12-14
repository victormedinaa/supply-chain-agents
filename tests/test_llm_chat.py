import json
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from bullwhip_bench.llm.chat import ChatError, ChatRequest
from bullwhip_bench.llm.openai_compatible import OpenAICompatibleChat
from bullwhip_bench.llm.prompt import (
    ORDER_SCHEMA,
    TEMPLATE_HASHES,
    TEMPLATE_VERSION,
    template_hash,
)
from bullwhip_bench.llm.replay import CachedChat, CacheMissError, ReplayCache, cache_key

FIXED_NOW = datetime(2026, 12, 14, tzinfo=UTC)
REQUEST = ChatRequest(
    template_version=TEMPLATE_VERSION,
    model="m",
    system="s",
    user="u",
    temperature=0.0,
    seed=0,
    max_tokens=16,
    json_schema=ORDER_SCHEMA,
)


def ticking_clock() -> Callable[[], float]:
    ticks = iter(range(1000))
    return lambda: float(next(ticks))


def completion_client(body: dict[str, object], status: int = 200) -> tuple[httpx.Client, list]:
    seen: list[dict[str, object]] = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(status, json=body)

    return httpx.Client(transport=httpx.MockTransport(respond)), seen


def test_client_sends_structured_output_request_and_reads_usage() -> None:
    body = {
        "choices": [{"message": {"content": '{"order": 7}'}}],
        "usage": {"prompt_tokens": 120, "completion_tokens": 6},
    }
    client, seen = completion_client(body)
    chat = OpenAICompatibleChat(client, "http://test/v1/", ticking_clock())

    reply = chat.complete(REQUEST)

    assert reply.text == '{"order": 7}'
    assert (reply.prompt_tokens, reply.completion_tokens, reply.usage_reported) == (120, 6, True)
    assert reply.latency_seconds == 1.0
    assert seen[0]["response_format"]["json_schema"]["schema"] == ORDER_SCHEMA
    assert (seen[0]["seed"], seen[0]["temperature"]) == (0, 0.0)


def test_client_estimates_tokens_without_usage() -> None:
    client, _ = completion_client({"choices": [{"message": {"content": '{"order": 1}'}}]})

    reply = OpenAICompatibleChat(client, "http://test/v1", ticking_clock()).complete(REQUEST)

    assert not reply.usage_reported
    assert reply.completion_tokens > 0


@pytest.mark.parametrize(("body", "status"), [({"error": "x"}, 500), ({"nope": 1}, 200)])
def test_client_raises_chat_error(body: dict[str, object], status: int) -> None:
    client, _ = completion_client(body, status)

    with pytest.raises(ChatError):
        OpenAICompatibleChat(client, "http://test/v1", ticking_clock()).complete(REQUEST)


def test_template_change_requires_version_bump() -> None:
    assert TEMPLATE_HASHES[TEMPLATE_VERSION] == template_hash()


@pytest.mark.parametrize(
    "changed",
    [
        replace(REQUEST, template_version=TEMPLATE_VERSION + 1),
        replace(REQUEST, user="u2"),
        replace(REQUEST, model="other"),
        replace(REQUEST, temperature=0.7),
    ],
)
def test_cache_key_covers_every_field(changed: ChatRequest) -> None:
    assert cache_key(changed, "v1") != cache_key(REQUEST, "v1")


def test_cache_key_covers_runtime_version() -> None:
    assert cache_key(REQUEST, "v1") != cache_key(REQUEST, "v2")


def test_replay_only_cache_reports_misses(tmp_path: Path) -> None:
    chat = CachedChat(ReplayCache(tmp_path / "c.jsonl"), "v1", None, lambda: FIXED_NOW)

    with pytest.raises(CacheMissError, match="record"):
        chat.complete(REQUEST)
