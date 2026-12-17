import time
from collections import defaultdict, deque

from fastapi import Request

MAX_TRACKED_KEYS = 10_000


class FailureRateLimiter:
    """In-memory sliding window of failures per key (per process)."""

    def __init__(self, max_failures: int, window_seconds: int):
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self._failures: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str, now: float) -> deque[float]:
        attempts = self._failures[key]
        while attempts and now - attempts[0] > self.window_seconds:
            attempts.popleft()
        if not attempts:
            del self._failures[key]
        return attempts

    def is_blocked(self, key: str) -> bool:
        if key not in self._failures:
            return False
        return len(self._prune(key, time.monotonic())) >= self.max_failures

    def register_failure(self, key: str) -> None:
        now = time.monotonic()
        if len(self._failures) >= MAX_TRACKED_KEYS:
            for tracked in list(self._failures):
                self._prune(tracked, now)
        if len(self._failures) < MAX_TRACKED_KEYS or key in self._failures:
            self._failures[key].append(now)

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)


# Per IP+username and per IP, so one client can't spray many usernames.
login_user_limiter = FailureRateLimiter(max_failures=5, window_seconds=15 * 60)
login_ip_limiter = FailureRateLimiter(max_failures=30, window_seconds=15 * 60)


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"
