import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

_PREFLIGHT_HEADERS = {
    "Access-Control-Allow-Methods": "*",
    "Access-Control-Allow-Headers": "*",
    "Access-Control-Max-Age": "600",
}

_cache: dict[str, tuple[bool, float]] = {}
_CACHE_TTL = 60.0


def invalidate_cors_cache() -> None:
    _cache.clear()


class DynamicCORSMiddleware(BaseHTTPMiddleware):
    """CORS middleware that allows static origins (from config) plus per-enterprise
    widget origins stored in the enterprise_settings collection."""

    def __init__(self, app, static_origins: list[str]) -> None:
        super().__init__(app)
        self._static: frozenset[str] = frozenset(static_origins)

    async def dispatch(self, request: Request, call_next):
        origin = request.headers.get("origin")
        if not origin:
            return await call_next(request)

        allowed = await self._is_allowed(origin)

        if not allowed:
            if request.method == "OPTIONS":
                return Response(status_code=403)
            return await call_next(request)

        if request.method == "OPTIONS":
            return Response(
                status_code=204,
                headers={
                    "Access-Control-Allow-Origin": origin,
                    "Access-Control-Allow-Credentials": "true",
                    "Vary": "Origin",
                    **_PREFLIGHT_HEADERS,
                },
            )

        response = await call_next(request)
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Vary"] = "Origin"
        return response

    async def _is_allowed(self, origin: str) -> bool:
        if "*" in self._static or origin in self._static:
            return True

        cached = _cache.get(origin)
        if cached is not None:
            allowed, ts = cached
            if time.monotonic() - ts < _CACHE_TTL:
                return allowed

        from app.api.infrastructure.database import Database

        db = Database.get_db()
        doc = await db["enterprise_settings"].find_one(
            {"allowed_origins": origin},
            {"_id": 1},
        )
        allowed = doc is not None
        _cache[origin] = (allowed, time.monotonic())
        return allowed
