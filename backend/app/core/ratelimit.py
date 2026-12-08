"""Per-IP sliding-window rate limit (spec §6.1 DoS): 60 requests/min general, 5 uploads/min.
In-memory, so it is per backend instance; fine for a single free-tier instance."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response


class SlidingWindow:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window: float = 60.0) -> float:
        """Record a hit. Returns 0 if allowed, else seconds until the next slot frees up."""
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > window:
                q.popleft()
            if len(q) >= limit:
                return window - (now - q[0])
            q.append(now)
            return 0.0


def client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: object, general: int, uploads: int) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self.general = general
        self.uploads = uploads
        self.window = SlidingWindow()

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.method == "OPTIONS" or request.url.path.endswith("/health"):
            return await call_next(request)
        ip = client_ip(request)
        wait = self.window.hit(f"g:{ip}", self.general)
        if not wait and request.method == "POST" and request.url.path.endswith("/sources/upload"):
            wait = self.window.hit(f"u:{ip}", self.uploads)
        if wait:
            return JSONResponse(
                {
                    "error": {
                        "code": "RATE_LIMITED",
                        "message": "Too many requests. Please slow down and try again shortly.",
                        "details": {"retry_after_seconds": round(wait, 1)},
                    }
                },
                status_code=429,
                headers={"Retry-After": str(max(1, int(wait)))},
            )
        return await call_next(request)
