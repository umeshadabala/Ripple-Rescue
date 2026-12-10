"""Lightweight in-memory rate limiter for expensive simulation/API endpoints."""

import time
from collections import defaultdict, deque
from threading import Lock
from typing import Deque, Dict

from fastapi import HTTPException, Request, status


class SlidingWindowRateLimiter:
    """Thread-safe per-client sliding window rate limiter."""

    def __init__(self, max_requests: int = 20, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str) -> None:
        """Raise HTTP 429 if the caller exceeds max_requests inside window_seconds."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=(
                        f"Rate limit exceeded ({self.max_requests} requests per "
                        f"{self.window_seconds}s). Please wait before retrying."
                    ),
                )
            bucket.append(now)

    def reset(self) -> None:
        """Clear all recorded timestamps (used in tests)."""
        with self._lock:
            self._buckets.clear()


simulation_rate_limiter = SlidingWindowRateLimiter(max_requests=30, window_seconds=60)


def enforce_simulation_rate_limit(request: Request) -> None:
    """FastAPI dependency enforcing rate limits by client host."""
    client_ip = request.client.host if request.client else "unknown"
    simulation_rate_limiter.check(client_ip)
