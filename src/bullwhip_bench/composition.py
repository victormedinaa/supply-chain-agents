"""Composition root: builds the chat model named by the config."""

import os
import time
from collections.abc import Callable
from datetime import UTC, datetime

import httpx

from bullwhip_bench.config import ConfigError, LLMConfig
from bullwhip_bench.llm.chat import ChatModel
from bullwhip_bench.llm.openai_compatible import OpenAICompatibleChat
from bullwhip_bench.llm.replay import CachedChat, ReplayCache
from bullwhip_bench.llm.stub import StubChat


def _utc_now() -> datetime:
    return datetime.now(UTC)


def build_chat(settings: LLMConfig, now: Callable[[], datetime] = _utc_now) -> ChatModel:
    """Chat model for the LLM policies, wrapped in the replay cache when configured.

    Replay mode never builds an HTTP client, so it runs offline.

    Raises
    ------
    ConfigError
        If ``api_key_env`` names an unset environment variable.
    """
    if settings.cache_mode == "off" or settings.cache_path is None:
        return _backend(settings)
    inner = None if settings.cache_mode == "replay" else _backend(settings)
    return CachedChat(ReplayCache(settings.cache_path), settings.runtime_version, inner, now)


def _backend(settings: LLMConfig) -> ChatModel:
    if settings.backend == "stub":
        return StubChat()
    api_key = None
    if settings.api_key_env is not None:
        api_key = os.environ.get(settings.api_key_env)
        if not api_key:
            raise ConfigError(f"environment variable {settings.api_key_env} is not set")
    client = httpx.Client(timeout=settings.timeout_seconds)
    return OpenAICompatibleChat(client, settings.base_url, time.perf_counter, api_key)
