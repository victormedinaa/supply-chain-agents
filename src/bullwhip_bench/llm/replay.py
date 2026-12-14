"""Replay cache that makes LLM runs reproducible offline.

The key hashes everything that can change a reply: prompt template version,
rendered system and user prompts, model id, sampling parameters, the JSON
schema and the serving runtime's version. Entries are appended to a JSON Lines
file and also record when and against which runtime they were made.
"""

import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from bullwhip_bench.llm.chat import ChatModel, ChatReply, ChatRequest

Now = Callable[[], datetime]


class CacheMissError(LookupError):
    """Raised in replay-only mode when a request has no cached reply."""


@dataclass(frozen=True)
class CacheEntry:
    """One recorded reply and its provenance."""

    key: str
    text: str
    prompt_tokens: int
    completion_tokens: int
    usage_reported: bool
    latency_seconds: float
    model: str
    runtime_version: str
    template_version: int
    recorded_at: str


def cache_key(request: ChatRequest, runtime_version: str) -> str:
    """SHA-256 over the request and the runtime version."""
    material = {**asdict(request), "runtime_version": runtime_version}
    encoded = json.dumps(material, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class ReplayCache:
    """JSON Lines store of :class:`CacheEntry`, loaded once and appended to."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.entries: dict[str, CacheEntry] = {}
        if path.is_file():
            for line in path.read_text(encoding="utf-8").splitlines():
                entry = CacheEntry(**json.loads(line))
                self.entries[entry.key] = entry

    def get(self, key: str) -> CacheEntry | None:
        """The entry for ``key``, if recorded."""
        return self.entries.get(key)

    def add(self, entry: CacheEntry) -> None:
        """Store ``entry`` in memory and append it to the file."""
        self.entries[entry.key] = entry
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(asdict(entry), ensure_ascii=False, sort_keys=True) + "\n")


class CachedChat:
    """Serve replies from a :class:`ReplayCache`, calling ``inner`` only on a miss.

    Parameters
    ----------
    inner
        Model to call on a miss; None makes the cache replay-only.
    now
        Clock for the ``recorded_at`` field of new entries.
    """

    def __init__(
        self, cache: ReplayCache, runtime_version: str, inner: ChatModel | None, now: Now
    ) -> None:
        self.cache = cache
        self.runtime_version = runtime_version
        self.inner = inner
        self.now = now
        self.hits = 0
        self.misses = 0

    def complete(self, request: ChatRequest) -> ChatReply:
        """Cached reply if present, else a recorded fresh one.

        Raises
        ------
        CacheMissError
            If the request is not cached and there is no inner model.
        """
        key = cache_key(request, self.runtime_version)
        entry = self.cache.get(key)
        if entry is not None:
            self.hits += 1
            return ChatReply(
                entry.text,
                entry.prompt_tokens,
                entry.completion_tokens,
                entry.usage_reported,
                entry.latency_seconds,
            )
        if self.inner is None:
            raise CacheMissError(
                f"no cached reply for key {key[:12]} in {self.cache.path}; "
                "record it with llm.cache_mode: record"
            )
        self.misses += 1
        reply = self.inner.complete(request)
        self.cache.add(self._entry(key, request, reply))
        return reply

    def _entry(self, key: str, request: ChatRequest, reply: ChatReply) -> CacheEntry:
        return CacheEntry(
            key=key,
            text=reply.text,
            prompt_tokens=reply.prompt_tokens,
            completion_tokens=reply.completion_tokens,
            usage_reported=reply.usage_reported,
            latency_seconds=reply.latency_seconds,
            model=request.model,
            runtime_version=self.runtime_version,
            template_version=request.template_version,
            recorded_at=self.now().isoformat(),
        )
