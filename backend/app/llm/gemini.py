"""Gemini fallback provider. Free-tier data may be used by Google, so the router never calls it
for confidential projects (spec §1.4, US-20)."""

from __future__ import annotations

import time
from typing import Any

import httpx

from app.llm.base import Completion, Message, ProviderError


class GeminiProvider:
    name = "gemini"
    trains_on_data = True

    def __init__(self, api_key: str, timeout: float, client: httpx.Client | None = None) -> None:
        self._client = client or httpx.Client(
            base_url="https://generativelanguage.googleapis.com/v1beta",
            headers={"x-goog-api-key": api_key},  # header, not query string, so keys never hit URL logs
            timeout=httpx.Timeout(timeout, connect=10.0),
        )

    def complete(
        self,
        messages: list[Message],
        *,
        model: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool = True,
    ) -> Completion:
        system = "\n\n".join(m.content for m in messages if m.role == "system")
        contents = [
            {"role": "model" if m.role == "assistant" else "user", "parts": [{"text": m.content}]}
            for m in messages
            if m.role != "system"
        ]
        body: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
        }
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        if json_mode:
            body["generationConfig"]["responseMimeType"] = "application/json"
        started = time.perf_counter()
        try:
            resp = self._client.post(f"/models/{model}:generateContent", json=body)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            raise ProviderError(f"Gemini network error: {type(exc).__name__}", kind="retryable") from exc
        if resp.status_code == 429:
            raise ProviderError("Gemini rate limit", kind="retryable", status=429)
        if resp.status_code >= 500:
            raise ProviderError(f"Gemini server error {resp.status_code}", kind="retryable", status=resp.status_code)
        if resp.status_code != 200:
            raise ProviderError(f"Gemini error {resp.status_code}", kind="fatal", status=resp.status_code)
        data = resp.json()
        try:
            text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
        except (KeyError, IndexError) as exc:
            raise ProviderError("Gemini returned no content", kind="bad_output") from exc
        usage = data.get("usageMetadata") or {}
        return Completion(
            text=text,
            model=model,
            provider=self.name,
            tokens_in=int(usage.get("promptTokenCount", 0)),
            tokens_out=int(usage.get("candidatesTokenCount", 0)),
            latency_ms=int((time.perf_counter() - started) * 1000),
        )
