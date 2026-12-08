"""Groq provider (OpenAI-compatible API). Groq does not train on API data, so it is the only
provider allowed for confidential projects."""

from __future__ import annotations

import re
import time
from typing import Any

import httpx

from app.llm.base import Completion, Message, ProviderError, Transcript


def _retry_after(resp: httpx.Response) -> float | None:
    raw = resp.headers.get("retry-after")
    if raw:
        try:
            return float(raw)
        except ValueError:
            pass
    # Groq also puts "Please try again in 7.66s" / "in 1m2.5s" in the message
    m = re.search(r"try again in (?:(\d+)m)?([\d.]+)s", resp.text)
    if m:
        return float(m.group(1) or 0) * 60 + float(m.group(2))
    return None


def classify_error(resp: httpx.Response) -> ProviderError:
    status = resp.status_code
    text = resp.text[:500]
    try:
        err: dict[str, Any] = resp.json().get("error", {}) or {}
    except ValueError:
        err = {}
    code = str(err.get("code", ""))
    msg = str(err.get("message", text))
    if status == 429 and "request too large" in msg.lower():
        # A single request bigger than a per-minute limit: retrying the same model can never succeed.
        return ProviderError(f"Groq request too large: {msg[:200]}", kind="too_large", status=status)
    if status == 429:
        exhausted = bool(re.search(r"per day|\(RPD\)|\(TPD\)", msg, re.IGNORECASE))
        ra = _retry_after(resp)
        if ra is not None and ra > 120:
            exhausted = True
        return ProviderError(
            f"Groq rate limit: {msg[:200]}",
            kind="exhausted" if exhausted else "retryable",
            retry_after=ra,
            status=status,
        )
    if status == 413 or code == "request_too_large" or "context_length" in code:
        return ProviderError(f"Groq request too large: {msg[:200]}", kind="too_large", status=status)
    if status == 400 and code == "json_validate_failed":
        failed = err.get("failed_generation")
        return ProviderError(
            "Model produced invalid JSON", kind="bad_output", status=status, raw_output=str(failed or "")
        )
    if status >= 500:
        return ProviderError(f"Groq server error {status}", kind="retryable", status=status)
    if status in (401, 403):
        return ProviderError("Groq rejected the API key", kind="fatal", status=status)
    if status == 404 or code == "model_not_found" or code == "model_decommissioned":
        return ProviderError(f"Groq model unavailable: {msg[:200]}", kind="exhausted", status=status)
    return ProviderError(f"Groq error {status}: {msg[:200]}", kind="fatal", status=status)


class GroqProvider:
    name = "groq"
    trains_on_data = False

    def __init__(self, api_key: str, base_url: str, timeout: float, client: httpx.Client | None = None) -> None:
        self._client = client or httpx.Client(
            base_url=base_url,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=httpx.Timeout(timeout, connect=10.0),
        )

    @staticmethod
    def _model_params(model: str) -> dict[str, Any]:
        # Keep hidden "thinking" short: it costs tokens from the per-minute budget.
        if model.startswith("openai/gpt-oss"):
            return {"reasoning_effort": "low", "include_reasoning": False}
        if model.startswith("qwen/"):
            return {"reasoning_effort": "none"}
        return {}

    def complete(
        self,
        messages: list[Message],
        *,
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool = True,
    ) -> Completion:
        body: dict[str, Any] = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
            **self._model_params(model),
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        started = time.perf_counter()
        try:
            resp = self._client.post("/chat/completions", json=body)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise ProviderError(f"Groq network error: {type(exc).__name__}", kind="retryable") from exc
        if resp.status_code != 200:
            raise classify_error(resp)
        data = resp.json()
        usage = data.get("usage") or {}
        choice = (data.get("choices") or [{}])[0]
        text = (choice.get("message") or {}).get("content") or ""
        if choice.get("finish_reason") == "length":
            raise ProviderError("Model output was cut off (max_tokens)", kind="bad_output", raw_output=text, status=200)
        return Completion(
            text=text,
            model=model,
            provider=self.name,
            tokens_in=int(usage.get("prompt_tokens", 0)),
            tokens_out=int(usage.get("completion_tokens", 0)),
            latency_ms=int((time.perf_counter() - started) * 1000),
        )

    def transcribe(self, audio: bytes, filename: str, *, model: str) -> Transcript:
        try:
            resp = self._client.post(
                "/audio/transcriptions",
                data={"model": model, "response_format": "verbose_json", "temperature": "0"},
                files={"file": (filename, audio)},
                timeout=httpx.Timeout(180.0, connect=10.0),
            )
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise ProviderError(f"Groq network error: {type(exc).__name__}", kind="retryable") from exc
        if resp.status_code != 200:
            raise classify_error(resp)
        data = resp.json()
        return Transcript(
            text=str(data.get("text", "")).strip(),
            language=data.get("language"),
            duration_seconds=float(data["duration"]) if data.get("duration") is not None else None,
            model=model,
        )
