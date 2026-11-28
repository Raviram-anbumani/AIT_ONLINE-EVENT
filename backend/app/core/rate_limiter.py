from collections import defaultdict, deque
from threading import Lock
import time

from fastapi import HTTPException, Request, status


class InMemoryRateLimiter:
    """Thread-safe sliding-window rate limiter without external infrastructure."""

    def __init__(self, *, max_requests: int = 20, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check_or_raise(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many authentication attempts. Please wait a moment and try again.",
                )
            bucket.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


auth_rate_limiter = InMemoryRateLimiter(max_requests=25, window_seconds=60)


def enforce_auth_rate_limit(scope: str):
    """FastAPI dependency enforcing basic per-IP login/registration rate limiting."""

    def _dependency(request: Request) -> None:
        client_host = request.client.host if request.client else "unknown"
        auth_rate_limiter.check_or_raise(f"{scope}:{client_host}")

    return _dependency
