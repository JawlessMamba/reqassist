"""FastAPI app factory."""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import items, projects
from app.core.config import Settings, get_settings
from app.core.errors import install_error_handlers
from app.core.logging import configure_logging, request_id_var, user_id_var
from app.core.ratelimit import RateLimitMiddleware
from app.schemas.api import ErrorResponse, HealthOut

log = logging.getLogger("reqassist.http")

ERROR_RESPONSES: dict[int | str, dict[str, object]] = {
    code: {"model": ErrorResponse} for code in (401, 404, 409, 413, 415, 422, 429, 502, 503)
}


def create_app(settings: Settings | None = None, *, recover_runs: bool = True) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if recover_runs:
            try:
                from app.db.pool import transaction
                from app.db.runs import fail_orphaned_runs

                with transaction() as conn:
                    n = fail_orphaned_runs(conn)
                if n:
                    log.warning("orphaned_runs_failed", extra={"count": n})
            except Exception:
                log.exception("startup_db_check_failed")
        yield
        from app.db.pool import close_pool

        close_pool()

    app = FastAPI(
        title="ReqAssist API",
        version=settings.app_version,
        lifespan=lifespan,
        docs_url="/docs" if settings.app_env != "production" else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.app_env != "production" else None,
    )
    install_error_handlers(app)

    app.add_middleware(
        RateLimitMiddleware, general=settings.rate_limit_per_minute, uploads=settings.upload_rate_limit_per_minute
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Content-Disposition"],
        max_age=600,
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        request_id_var.set(rid)
        user_id_var.set(None)
        started = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        log.info(
            "request",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "ms": int((time.perf_counter() - started) * 1000),
            },
        )
        return response

    @app.get("/health", response_model=HealthOut, tags=["health"])
    @app.get("/api/v1/health", response_model=HealthOut, tags=["health"], include_in_schema=False)
    def health() -> HealthOut:
        return HealthOut(status="ok", version=settings.app_version)

    app.include_router(projects.router, prefix="/api/v1", responses=ERROR_RESPONSES)
    app.include_router(items.router, prefix="/api/v1", responses=ERROR_RESPONSES)
    return app


_app: FastAPI | None = None


def __getattr__(name: str) -> FastAPI:
    # `uvicorn app.main:app` — built lazily so importing this module (e.g. in tests) has no side effects.
    global _app
    if name == "app":
        if _app is None:
            _app = create_app()
        return _app
    raise AttributeError(name)
