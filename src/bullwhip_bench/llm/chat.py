"""The chat-model contract and its request and reply values."""

from dataclasses import dataclass
from typing import Protocol

CHARS_PER_TOKEN_ESTIMATE = 4


@dataclass(frozen=True)
class ChatRequest:
    """One single-turn completion request.

    Attributes
    ----------
    template_version
        Version of the prompt template that rendered ``system`` and ``user``.
    json_schema
        JSON schema the reply must follow, passed as structured-output constraint.
    """

    template_version: int
    model: str
    system: str
    user: str
    temperature: float
    seed: int
    max_tokens: int
    json_schema: dict[str, object]


@dataclass(frozen=True)
class ChatReply:
    """Reply text with token counts and wall-clock latency.

    Attributes
    ----------
    usage_reported
        True when the server returned token counts; otherwise they are estimated
        as characters divided by ``CHARS_PER_TOKEN_ESTIMATE``.
    """

    text: str
    prompt_tokens: int
    completion_tokens: int
    usage_reported: bool
    latency_seconds: float


class ChatModel(Protocol):
    """Anything that turns a :class:`ChatRequest` into a :class:`ChatReply`."""

    def complete(self, request: ChatRequest) -> ChatReply:
        """Return the model's reply; raise :class:`ChatError` on transport failure."""
        ...


class ChatError(RuntimeError):
    """Raised when a chat backend cannot produce a reply."""


def estimate_tokens(text: str) -> int:
    """Rough token count for servers that omit usage fields."""
    return max(1, -(-len(text) // CHARS_PER_TOKEN_ESTIMATE))
