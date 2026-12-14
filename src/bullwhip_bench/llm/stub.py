"""Deterministic offline stand-in for a chat model, for tests and smoke runs."""

import json
import re

from bullwhip_bench.llm.chat import ChatReply, ChatRequest, estimate_tokens

INCOMING_PATTERN = re.compile(r"Demand you received today: (\d+)")
INVALID_REPLY = "I would order a moderate amount."


class StubChat:
    """Replies with today's incoming demand as the order, a pass-through rule.

    Parameters
    ----------
    invalid_every
        If set, every ``invalid_every``-th reply is free text instead of JSON,
        to exercise the fallback path.
    """

    def __init__(self, invalid_every: int | None = None) -> None:
        self.invalid_every = invalid_every
        self.calls = 0

    def complete(self, request: ChatRequest) -> ChatReply:
        """Parse the incoming demand from the user prompt and echo it as the order."""
        self.calls += 1
        if self.invalid_every and self.calls % self.invalid_every == 0:
            text = INVALID_REPLY
        else:
            match = INCOMING_PATTERN.search(request.user)
            text = json.dumps({"order": int(match.group(1)) if match else 0})
        prompt_tokens = estimate_tokens(request.system + request.user)
        return ChatReply(text, prompt_tokens, estimate_tokens(text), False, 0.0)
