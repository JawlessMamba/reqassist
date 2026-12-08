"""Builds the process-wide LLM router from settings. Tests replace it via set_router()."""

from __future__ import annotations

import threading

from app.core.config import Settings, get_settings
from app.llm.base import Transcript
from app.llm.gemini import GeminiProvider
from app.llm.groq import GroqProvider
from app.llm.limiter import ModelLimiter
from app.llm.router import LLMRouter

_router: LLMRouter | None = None
_lock = threading.Lock()


def build_router(settings: Settings) -> LLMRouter:
    groq = GroqProvider(settings.groq_api_key, settings.groq_base_url, settings.llm_timeout_seconds)
    gemini = GeminiProvider(settings.gemini_api_key, settings.llm_timeout_seconds) if settings.gemini_api_key else None
    limiter = ModelLimiter(
        settings.llm_tokens_per_minute,
        settings.llm_requests_per_minute,
        overrides={settings.gemini_model: (250_000, 10)},
        output_caps=settings.output_caps,
    )

    def _transcribe(audio: bytes, filename: str) -> Transcript:
        return groq.transcribe(audio, filename, model=settings.whisper_model)

    return LLMRouter(
        groq=groq,
        gemini=gemini,
        gemini_model=settings.gemini_model if gemini else None,
        large_models=settings.large_models,
        small_models=settings.small_models,
        limiter=limiter,
        max_retries=settings.llm_max_retries,
        transcriber=_transcribe,
    )


def get_router() -> LLMRouter:
    global _router
    if _router is None:
        with _lock:
            if _router is None:
                _router = build_router(get_settings())
    return _router


def set_router(router: LLMRouter | None) -> None:
    global _router
    _router = router
