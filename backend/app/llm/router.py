"""The only entry point for model calls (spec §5.3 "LLM layer", §8.3).

- picks provider+model per tier, spilling over to the Groq model whose per-minute budget frees up first
- retries 429/5xx/timeouts with exponential backoff (1s, 2s, 4s + jitter), honouring Retry-After
- falls back to the next model when one is out of daily quota; Gemini only for NON-confidential projects
- validates JSON against a Pydantic schema, with one repair call, else LLM_OUTPUT_INVALID
- records tokens, calls and models into RunUsage
"""

from __future__ import annotations

import json
import logging
import random
import re
import time
from collections.abc import Callable
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.core.errors import AppError
from app.llm.base import ChatProvider, Completion, Message, ProviderError, Tier, Transcript, estimate_tokens
from app.llm.limiter import ModelLimiter
from app.llm.usage import RunUsage
from app.prompts.loader import load_prompt

T = TypeVar("T", bound=BaseModel)
log = logging.getLogger("reqassist.llm")

BACKOFF = [1.0, 2.0, 4.0]
SPILL_OVER_SECONDS = 6.0  # if the preferred model must wait longer than this, use a free one
MAX_TOTAL_ATTEMPTS = 8
OUTPUT_RESERVE = 0.4  # share of max_tokens reserved in the TPM bucket before a call


def parse_json(text: str, schema: type[T]) -> T:
    cleaned = text.strip()
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    if not cleaned.startswith(("{", "[")):
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            cleaned = cleaned[start : end + 1]
    data = json.loads(cleaned)
    return schema.model_validate(data)


def _short_error(err: Exception) -> str:
    if isinstance(err, ValidationError):
        parts = [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in err.errors()[:6]]
        return "; ".join(parts)
    return str(err)[:300]


class LLMRouter:
    def __init__(
        self,
        *,
        groq: ChatProvider,
        large_models: list[str],
        small_models: list[str],
        limiter: ModelLimiter,
        gemini: ChatProvider | None = None,
        gemini_model: str | None = None,
        max_retries: int = 3,
        sleep: Callable[[float], None] = time.sleep,
        transcriber: Callable[[bytes, str], Transcript] | None = None,
    ) -> None:
        self.groq = groq
        self.gemini = gemini
        self.gemini_model = gemini_model
        bulk = list(dict.fromkeys([*large_models, *small_models]))
        self.tiers: dict[Tier, list[str]] = {"large": large_models, "small": small_models, "bulk": bulk}
        self.limiter = limiter
        self.max_retries = max_retries
        self._sleep = sleep
        self._transcriber = transcriber

    # ------------------------------------------------------------------ selection
    def _pick(self, models: list[str], tokens: int, output: int) -> str:
        waits = [(self.limiter.estimate_wait(m, tokens, output), i, m) for i, m in enumerate(models)]
        if waits[0][0] <= SPILL_OVER_SECONDS:
            return models[0]
        return min(waits)[2]

    def _call(
        self,
        messages: list[Message],
        *,
        tier: Tier,
        temperature: float,
        max_tokens: int,
        confidential: bool,
        usage: RunUsage | None,
    ) -> Completion:
        chain = [m for m in self.tiers[tier] if self.limiter.can_serve(m, max_tokens)]
        # Measured outputs are 25-35% of max_tokens; settle() corrects the bucket with the real count afterwards.
        estimate = sum(estimate_tokens(m.content) for m in messages) + int(max_tokens * OUTPUT_RESERVE)
        failures: dict[str, int] = {}
        last: ProviderError | None = None

        for _ in range(MAX_TOTAL_ATTEMPTS):
            live = [m for m in chain if not self.limiter.is_exhausted(m) and failures.get(m, 0) < self.max_retries]
            provider: ChatProvider
            if live:
                model = self._pick(live, estimate, max_tokens)
                provider = self.groq
            elif (
                not confidential
                and self.gemini is not None
                and self.gemini_model
                and failures.get(self.gemini_model, 0) < self.max_retries
            ):
                model, provider = self.gemini_model, self.gemini
            else:
                break

            waited = self.limiter.acquire(model, estimate, max_tokens)
            try:
                comp = provider.complete(messages, model=model, temperature=temperature, max_tokens=max_tokens)
            except ProviderError as err:
                last = err
                log.warning(
                    "llm_call_failed",
                    extra={
                        "provider": provider.name,
                        "model": model,
                        "kind": err.kind,
                        "status": err.status,
                        "retry_after": err.retry_after,
                        "error": str(err)[:200],
                    },
                )
                if err.kind == "bad_output":
                    self.limiter.settle(model, estimate, estimate)
                    if usage:
                        usage.record_call(
                            provider.name, model, estimate_tokens(" ".join(m.content for m in messages)), 0
                        )
                    raise
                if err.kind == "exhausted":
                    self.limiter.mark_exhausted(model)
                    continue
                if err.kind in ("too_large", "fatal"):
                    failures[model] = self.max_retries
                    continue
                failures[model] = failures.get(model, 0) + 1
                n = failures[model]
                delay = err.retry_after if err.retry_after is not None else BACKOFF[min(n - 1, 2)]
                delay += random.uniform(0, 0.5)  # noqa: S311 - jitter, not crypto
                self.limiter.pause(model, delay)
                if len(live) <= 1:
                    self._sleep(min(delay, 30.0))
                continue

            self.limiter.settle(model, estimate, comp.tokens_in + comp.tokens_out)
            if usage:
                usage.record_call(comp.provider, comp.model, comp.tokens_in, comp.tokens_out)
            log.info(
                "llm_call",
                extra={
                    "provider": comp.provider,
                    "model": comp.model,
                    "tokens_in": comp.tokens_in,
                    "tokens_out": comp.tokens_out,
                    "latency_ms": comp.latency_ms,
                    "queued_ms": round(waited * 1000),
                },
            )
            return comp

        if confidential and self.gemini is not None:
            message = (
                "Groq is unavailable or out of free quota right now. This project is confidential, so we did not "
                "send it to the fallback provider. Try again later, or turn off confidential mode."
            )
        else:
            message = "The AI provider is unavailable or out of free quota right now. Please try again later."
        raise AppError(
            "PROVIDER_UNAVAILABLE",
            message,
            503,
            {"reason": last.kind if last else "no_candidates"},
        )

    # ------------------------------------------------------------------ public API
    def complete_json(
        self,
        messages: list[Message],
        schema: type[T],
        *,
        tier: Tier,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        confidential: bool = True,
        usage: RunUsage | None = None,
    ) -> T:
        try:
            text = self._call(
                messages,
                tier=tier,
                temperature=temperature,
                max_tokens=max_tokens,
                confidential=confidential,
                usage=usage,
            ).text
        except ProviderError as err:  # bad_output: go straight to repair
            text = err.raw_output or ""
        try:
            result = parse_json(text, schema)
            if usage:
                usage.record_validation("valid")
            return result
        except (ValueError, ValidationError) as first_err:
            error = _short_error(first_err)

        repair = load_prompt("repair")
        if usage:
            usage.record_prompt("repair", repair.version)
        repair_messages = [
            *messages,
            Message("assistant", text[:8000] or "(empty)"),
            Message("user", repair.render(error=error)),
        ]
        try:
            text2 = self._call(
                repair_messages,
                tier=tier,
                temperature=0.0,
                max_tokens=max_tokens,
                confidential=confidential,
                usage=usage,
            ).text
        except ProviderError as err:
            text2 = err.raw_output or ""
        try:
            result = parse_json(text2, schema)
            if usage:
                usage.record_validation("repaired")
            return result
        except (ValueError, ValidationError) as second_err:
            if usage:
                usage.record_validation("invalid")
            log.warning("llm_output_invalid", extra={"schema": schema.__name__, "error": _short_error(second_err)})
            raise AppError(
                "LLM_OUTPUT_INVALID",
                "The AI returned an unusable answer twice. Please try again.",
                502,
                {"schema": schema.__name__},
            ) from second_err

    def transcribe(self, audio: bytes, filename: str) -> Transcript:
        """Speech-to-text via Groq Whisper (Groq only: audio is always treated as confidential)."""
        if self._transcriber is None:
            raise AppError("PROVIDER_UNAVAILABLE", "Transcription is not configured.", 503)
        last: ProviderError | None = None
        for attempt in range(self.max_retries):
            try:
                return self._transcriber(audio, filename)
            except ProviderError as err:
                last = err
                if err.kind != "retryable":
                    break
                delay = err.retry_after if err.retry_after is not None else BACKOFF[min(attempt, 2)]
                self._sleep(min(delay + random.uniform(0, 0.5), 30.0))  # noqa: S311
        if last and last.kind == "exhausted":
            raise AppError("QUOTA_EXCEEDED", "The free transcription quota is used up for today.", 429)
        raise AppError("PROVIDER_UNAVAILABLE", "Transcription failed. Please retry in a minute.", 503)
