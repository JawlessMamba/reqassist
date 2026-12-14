"""Application settings (pydantic-settings). The app refuses to start if a required value is missing."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"
    app_version: str = "0.1.0"
    log_level: str = "INFO"

    # Supabase
    supabase_url: str = Field(min_length=8)
    supabase_service_role_key: str = Field(min_length=10)
    # Only for projects still on the legacy shared JWT secret; new projects use JWKS (asymmetric keys).
    supabase_jwt_secret: str | None = None
    jwt_audience: str = "authenticated"
    # Tolerated clock difference between this server and Supabase when checking iat/exp/nbf.
    jwt_leeway_seconds: int = Field(default=60, ge=0, le=300)
    database_url: str = Field(min_length=10)
    db_pool_max: int = 8

    # LLM providers
    groq_api_key: str = Field(min_length=10)
    groq_base_url: str = "https://api.groq.com/openai/v1"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"
    # Model chains per tier: first entry is preferred; later entries are spill-over/fallbacks (all Groq).
    llm_large_models: str = "openai/gpt-oss-120b,qwen/qwen3.8-27b,openai/gpt-oss-20b"
    llm_small_models: str = "openai/gpt-oss-20b,qwen/qwen3.8-27b"
    whisper_model: str = "whisper-large-v3-turbo"
    # Free-tier per-model limits (verify in the Groq console before deploying, spec §2.4)
    llm_tokens_per_minute: int = 8000
    llm_requests_per_minute: int = 30
    # Output-tokens-per-minute caps, "model=limit,...". Measured 2026-12-08: qwen3.8-27b rejects any request
    # with max_tokens > 1000 (not shown in Groq's rate-limit headers, only in the 429 message).
    llm_output_caps: str = "qwen/qwen3.8-27b=1000"
    llm_timeout_seconds: float = 90.0
    llm_max_retries: int = 3

    # Product limits
    frontend_origins: str = "http://localhost:3000"
    storage_backend: Literal["supabase", "local"] = "supabase"
    storage_bucket: str = "sources"
    daily_analysis_limit: int = 5
    max_text_chars: int = 50_000
    max_document_bytes: int = 10 * 1024 * 1024
    max_audio_bytes: int = 25 * 1024 * 1024
    max_docx_uncompressed_bytes: int = 50 * 1024 * 1024
    rate_limit_per_minute: int = 60
    upload_rate_limit_per_minute: int = 5

    @field_validator(
        "supabase_url",
        "supabase_service_role_key",
        "supabase_jwt_secret",
        "database_url",
        "groq_api_key",
        "gemini_api_key",
        "frontend_origins",
        mode="before",
    )
    @classmethod
    def _strip_whitespace(cls, v: object) -> object:
        # Values pasted into hosting dashboards often carry a stray space or newline, which breaks
        # HTTP headers and URLs in ways that are hard to spot.
        return v.strip() if isinstance(v, str) else v

    @field_validator("supabase_url")
    @classmethod
    def _strip_slash(cls, v: str) -> str:
        return v.rstrip("/")

    @property
    def cors_origins(self) -> list[str]:
        # Browsers send Origin without a trailing slash; tolerate one pasted into the setting.
        return [o.strip().rstrip("/") for o in self.frontend_origins.split(",") if o.strip()]

    @property
    def large_models(self) -> list[str]:
        return [m.strip() for m in self.llm_large_models.split(",") if m.strip()]

    @property
    def small_models(self) -> list[str]:
        return [m.strip() for m in self.llm_small_models.split(",") if m.strip()]

    @property
    def output_caps(self) -> dict[str, int]:
        pairs = (p.split("=", 1) for p in self.llm_output_caps.split(",") if "=" in p)
        return {m.strip(): int(n) for m, n in pairs}

    @property
    def jwks_url(self) -> str:
        return f"{self.supabase_url}/auth/v1/.well-known/jwks.json"

    @property
    def jwt_issuer(self) -> str:
        return f"{self.supabase_url}/auth/v1"


@lru_cache
def get_settings() -> Settings:
    return Settings()
