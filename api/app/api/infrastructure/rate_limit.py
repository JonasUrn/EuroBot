from collections import defaultdict
from time import time

from fastapi import HTTPException, Request

from app.config import config


class SimpleRateLimiter:
    """In-memory per-IP sliding-window rate limiter."""

    def __init__(self, max_requests: int = 30, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._requests: dict[str, list[float]] = defaultdict(list)

    def __call__(self, request: Request) -> None:
        ip = request.client.host if request.client else "unknown"
        now = time()
        window_start = now - self.window_seconds

        self._requests[ip] = [t for t in self._requests[ip] if t > window_start]

        if len(self._requests[ip]) >= self.max_requests:
            raise HTTPException(status_code=429, detail="Too many requests")

        self._requests[ip].append(now)


public_rate_limiter = SimpleRateLimiter(
    max_requests=config["rate_limit_public_max_requests"],
    window_seconds=config["rate_limit_public_window_seconds"],
)
admin_login_rate_limiter = SimpleRateLimiter(max_requests=5, window_seconds=900)
register_rate_limiter = SimpleRateLimiter(max_requests=10, window_seconds=900)
anonymous_rate_limiter = SimpleRateLimiter(
    max_requests=config["rate_limit_anonymous_max_requests"],
    window_seconds=config["rate_limit_anonymous_window_seconds"],
)
anonymous_message_rate_limiter = SimpleRateLimiter(
    max_requests=config["rate_limit_anonymous_message_max_requests"],
    window_seconds=config["rate_limit_anonymous_message_window_seconds"],
)
# GDPR Art. 15/17 endpoints. Deliberately tight: an export is a bulk read of
# everything held about a person and an erasure is irreversible, so neither has
# a legitimate high-frequency use. These are also the first signals Task E1
# will watch for, and a limiter here keeps the volume it has to reason about
# bounded.
data_rights_rate_limiter = SimpleRateLimiter(
    max_requests=config["rate_limit_data_rights_max_requests"],
    window_seconds=config["rate_limit_data_rights_window_seconds"],
)
