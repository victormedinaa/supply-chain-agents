"""Client for any ``/chat/completions`` endpoint in the OpenAI format, Ollama included.

Ollama (checked against its source on 2026-12-14) maps ``response_format`` of
type ``json_schema`` to its grammar-constrained ``format``, forwards ``seed``
and ``temperature``, and fills ``usage.prompt_tokens`` and
``usage.completion_tokens``.
"""

from collections.abc import Callable

import httpx
from pydantic import BaseModel, ValidationError

from bullwhip_bench.llm.chat import ChatError, ChatReply, ChatRequest, estimate_tokens

Clock = Callable[[], float]


class _Message(BaseModel):
    content: str | None = None


class _Choice(BaseModel):
    message: _Message


class _Usage(BaseModel):
    prompt_tokens: int
    completion_tokens: int


class _Completion(BaseModel):
    choices: list[_Choice]
    usage: _Usage | None = None


class OpenAICompatibleChat:
    """Chat model served over HTTP.

    Parameters
    ----------
    client
        HTTP client; tests pass one built on ``httpx.MockTransport``.
    base_url
        Endpoint root, for example ``http://localhost:11434/v1``.
    clock
        Monotonic clock in seconds, used to time each request.
    api_key
        Bearer token, or None when the server needs none.
    """

    def __init__(
        self, client: httpx.Client, base_url: str, clock: Clock, api_key: str | None = None
    ) -> None:
        self.client = client
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.clock = clock
        self.headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}

    def complete(self, request: ChatRequest) -> ChatReply:
        """POST the request and parse the first choice.

        Raises
        ------
        ChatError
            On HTTP errors, timeouts or a malformed response body.
        """
        started = self.clock()
        try:
            response = self.client.post(self.url, json=_payload(request), headers=self.headers)
            response.raise_for_status()
            completion = _Completion.model_validate(response.json())
        except (httpx.HTTPError, ValidationError, ValueError) as error:
            raise ChatError(f"chat request to {self.url} failed: {error}") from error
        latency = self.clock() - started
        if not completion.choices:
            raise ChatError(f"chat response from {self.url} has no choices")
        text = completion.choices[0].message.content or ""
        if completion.usage is None:
            return ChatReply(
                text,
                estimate_tokens(request.system + request.user),
                estimate_tokens(text),
                usage_reported=False,
                latency_seconds=latency,
            )
        usage = completion.usage
        return ChatReply(text, usage.prompt_tokens, usage.completion_tokens, True, latency)


def _payload(request: ChatRequest) -> dict[str, object]:
    return {
        "model": request.model,
        "messages": [
            {"role": "system", "content": request.system},
            {"role": "user", "content": request.user},
        ],
        "temperature": request.temperature,
        "seed": request.seed,
        "max_tokens": request.max_tokens,
        "stream": False,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "order", "strict": True, "schema": request.json_schema},
        },
    }
