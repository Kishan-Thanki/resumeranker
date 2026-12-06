"""Framework-independent, in-memory request rate limiting."""

from __future__ import annotations

import threading
import time
from collections import deque

from console.config import parse_bool_env, parse_float_env, parse_int_env


class RateLimiter:
    """Track per-client burst and daily request limits."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = {}
        self._daily_hits: dict[str, deque[float]] = {}
        self._blocked_attempts: dict[str, int] = {}

    @staticmethod
    def _prune(hits: deque[float], window: float, now: float) -> None:
        while hits and now - hits[0] > window:
            hits.popleft()

    @staticmethod
    def _retry_after(hits: deque[float], window: float, now: float) -> float:
        if not hits:
            return 0.0
        return max(window - (now - hits[0]), 0.0)

    def check(self, client_key: str) -> tuple[bool, float, bool]:
        """Return allowed, retry-after seconds and human-check indicator."""

        if not client_key:
            raise ValueError("Client key must not be empty.")

        now = time.monotonic()

        burst_limit = max(1, parse_int_env("RATE_LIMIT_MAX_REQUESTS", 5))
        burst_window = parse_float_env("RATE_LIMIT_WINDOW_SECONDS", 600.0)
        daily_limit = max(1, parse_int_env("DAILY_REQUEST_LIMIT", 10))
        daily_window = parse_float_env("DAILY_WINDOW_SECONDS", 86400.0)

        with self._lock:
            burst = self._hits.setdefault(client_key, deque())
            daily = self._daily_hits.setdefault(client_key, deque())

            self._prune(burst, burst_window, now)
            self._prune(daily, daily_window, now)

            retry_after = 0.0

            if len(burst) >= burst_limit:
                retry_after = self._retry_after(burst, burst_window, now)
            elif len(daily) >= daily_limit:
                retry_after = self._retry_after(daily, daily_window, now)

            if retry_after > 0:
                attempts = self._blocked_attempts.get(client_key, 0) + 1
                self._blocked_attempts[client_key] = attempts

                requires_check = parse_bool_env(
                    "HUMAN_CHECK_ENABLED", False
                ) and attempts >= max(1, parse_int_env("HUMAN_CHECK_THRESHOLD", 3))

                return False, retry_after, requires_check

            burst.append(now)
            daily.append(now)
            self._blocked_attempts[client_key] = 0

            return True, 0.0, False
