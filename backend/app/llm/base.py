"""Provider-neutral types for the LLM layer. Only app/llm/* talks to provider APIs (spec §8.3)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

# "bulk" = the large models first, then the small ones as spill-over: for high-volume, well-structured work
# (user stories) where waiting on an 8k-TPM bucket costs more than a slightly smaller model.
Tier = Literal["large", "small", "bulk"]


@dataclass(frozen=True)
class Message:
    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True)
class Completion:
    text: str
    model: str
    provider: str
    tokens_in: int
    tokens_out: int
    latency_ms: int


@dataclass(frozen=True)
class Transcript:
    text: str
    language: str | None
    duration_seconds: float | None
    model: str


class ProviderError(Exception):
    """kind: retryable (429/5xx/timeout), exhausted (daily quota gone), bad_output (model broke JSON),
    too_large (request exceeds model limits), fatal (auth/config — do not retry)."""

    def __init__(
        self,
        message: str,
        *,
        kind: Literal["retryable", "exhausted", "bad_output", "too_large", "fatal"],
        retry_after: float | None = None,
        status: int | None = None,
        raw_output: str | None = None,
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.retry_after = retry_after
        self.status = status
        self.raw_output = raw_output


class ChatProvider(Protocol):
    name: str
    trains_on_data: bool  # Gemini free tier may use data for training -> never for confidential projects

    def complete(
        self,
        messages: list[Message],
        *,
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool = True,
    ) -> Completion: ...


def estimate_tokens(text: str) -> int:
    # ~3.5 chars/token for English; Roman Urdu and Urdu script tokenize worse, so stay conservative.
    return max(1, int(len(text) / 3.2))
