"""Typed application errors and the single exception handler (spec §5.2)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("reqassist.errors")


class AppError(Exception):
    """Raise this anywhere; the handler turns it into {"error": {...}}."""

    def __init__(self, code: str, message: str, status: int, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.details = details or {}


def unauthorized(message: str = "Sign in again to continue.") -> AppError:
    return AppError("UNAUTHORIZED", message, 401)


def not_found(what: str = "Resource") -> AppError:
    # Also used for other orgs' resources so ids cannot be probed (spec §6.2).
    return AppError("NOT_FOUND", f"{what} not found.", 404)


def validation(message: str, details: dict[str, Any] | None = None) -> AppError:
    return AppError("VALIDATION_ERROR", message, 422, details)


def conflict(message: str) -> AppError:
    return AppError("CONFLICT", message, 409)


def _body(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details or {}}}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(_body(exc.code, exc.message, exc.details), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {"field": ".".join(str(p) for p in e.get("loc", ())[1:]), "message": e.get("msg", "")} for e in exc.errors()
        ]
        return JSONResponse(_body("VALIDATION_ERROR", "Some fields are invalid.", {"errors": errors}), 422)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {401: "UNAUTHORIZED", 404: "NOT_FOUND", 405: "NOT_FOUND", 413: "FILE_TOO_LARGE"}.get(
            exc.status_code, "INTERNAL"
        )
        return JSONResponse(_body(code, str(exc.detail)), status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        # Generic message to the client; details only in server logs (spec §6.1).
        log.exception("unhandled_error", extra={"path": request.url.path})
        return JSONResponse(_body("INTERNAL", "Something went wrong on our side. Please try again."), 500)
