"""
Sliding-window rate limiter for authentication endpoints.

In-memory and per process. That matches the current single-worker deployment;
with several workers or instances, back it with a shared store (e.g. Redis)
behind the same `hit()` interface.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class RateLimiter:
    SWEEP_EVERY = 1024      # calls between sweeps of idle keys

    def __init__(self, clock=time.monotonic) -> None:
        self._expiry: dict[str, float] = {}      # key -> time after which it holds nothing (Phase 24)
        self._blocked: dict[str, float] = {}
        self._calls = 0
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()
        self._clock = clock

    def hit(self, key: str, limit: int, window: int) -> tuple[bool, int]:
        """Count one attempt. Returns (allowed, retry_after_seconds)."""
        now = self._clock()
        with self._lock:
            self._calls += 1
            if self._calls % self.SWEEP_EVERY == 0:
                self._sweep(now)
            q = self._hits[key]
            while q and q[0] <= now - window:
                q.popleft()
            if len(q) >= limit:
                return False, max(1, int(q[0] + window - now) + 1)
            q.append(now)
            self._expiry[key] = now + window
            return True, 0

    def _sweep(self, now: float) -> None:
        """Forget keys whose window has passed. Keys come from client input (e-mail, address), so without this an
        attacker who varies them would grow the table without limit."""
        for key in [k for k, t in self._expiry.items() if t <= now]:
            self._hits.pop(key, None)
            self._expiry.pop(key, None)
        for key in [k for k, t in self._blocked.items() if t <= now]:
            self._blocked.pop(key, None)

    def first_block(self, key: str, window: int) -> bool:
        """True once per window for a blocked key, so one audit event is written and not one per refused request."""
        now = self._clock()
        with self._lock:
            if self._blocked.get(key, 0) > now:
                return False
            self._blocked[key] = now + window
            return True

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._hits.clear()
                self._expiry.clear()
                self._blocked.clear()
            else:
                self._hits.pop(key, None)
                self._expiry.pop(key, None)
