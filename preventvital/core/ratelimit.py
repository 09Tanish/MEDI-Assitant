"""
Rate limits.

* SharedRateLimiter keeps one counter per key in the application database. Every process and instance sees the same
  count, and a crash, a worker restart or a new release does not clear it (audit finding AUD-06-003). It serves every
  limit under /api/v1: sign-in, registration, password reset, second factor, uploads and the other account features.
* RateLimiter keeps its counts in process memory. It is used for the anonymous chat and the public knowledge questions
  only: both must recognise an emergency while the database is down or slow, so their limit may not wait for it.
"""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import logging
import math
import threading
import time
from collections import defaultdict, deque

from sqlalchemy import delete, select, update
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.exc import SQLAlchemyError

log = logging.getLogger(__name__)


def network_key(address: str | None) -> str:
    """One key per IPv4 address and per IPv6 /64 network: a single IPv6 customer holds 2**64 addresses."""
    try:
        ip = ipaddress.ip_address(address or "")
    except ValueError:
        return "unknown"
    if ip.version == 6:
        if ip.ipv4_mapped:
            return str(ip.ipv4_mapped)
        return str(ipaddress.ip_network((ip, 64), strict=False))
    return str(ip)


class SharedRateLimiter:
    """Sliding-window counter: the count of the current window plus the still valid share of the window before.

    Exact while a key is new: attempt number `limit + 1` is refused. Over a long time at most `limit` attempts per
    window pass; within one window's length, in the worst case, one and a half times the limit.
    """
    SWEEP_EVERY = 500       # calls between removals of expired rows, in addition to the hourly maintenance

    def __init__(self, db, secret: str, clock=time.time) -> None:
        self._db, self._secret, self._clock = db, secret.encode(), clock
        self._calls = 0
        self._insert = postgresql.insert if db.engine.dialect.name == "postgresql" else sqlite.insert

    def _hash(self, key: str) -> str:
        return hmac.new(self._secret, b"rate-limit:" + key.encode(), hashlib.sha256).hexdigest()

    def _locked_row(self, s, key_hash: str, now: int, window: int):
        """The row of this key, locked until the transaction ends (PostgreSQL: the row, SQLite: the database)."""
        from ..models import RateLimit
        for _ in range(5):
            s.execute(self._insert(RateLimit).values(key_hash=key_hash, started_ms=now, used=0, used_before=0,
                                                     noted_until_ms=0, expires_ms=now + 2 * window)
                      .on_conflict_do_nothing(index_elements=["key_hash"]))
            row = s.scalar(select(RateLimit).where(RateLimit.key_hash == key_hash).with_for_update())
            if row is not None:         # None: a sweep removed the expired row between the two statements
                return row
        raise RuntimeError("rate limit row could not be created")

    def hit(self, key: str, limit: int, window: int) -> tuple[bool, int]:
        """Count one attempt. Returns (allowed, retry_after_seconds). A refused attempt is not counted."""
        from .db import independent_session
        now, width = int(self._clock() * 1000), window * 1000
        self._calls += 1
        if self._calls % self.SWEEP_EVERY == 0:
            self.sweep()
        with independent_session(self._db) as s:
            row = self._locked_row(s, self._hash(key), now, width)
            passed = max(0, now - row.started_ms)
            if passed >= 2 * width:
                row.started_ms, row.used, row.used_before, passed = now, 0, 0, 0
            elif passed >= width:
                row.started_ms, row.used_before, row.used = row.started_ms + width, row.used, 0
                passed -= width
            weighted = row.used + row.used_before * (1 - passed / width)
            if weighted + 1 > limit + 1e-9:
                if row.used >= limit:       # this window is full: wait for its end, then for its share to shrink
                    wait = width - passed + width * (1 - max(0, limit - 1) / max(1, row.used))
                else:
                    wait = width * (1 - (limit - 1 - row.used) / row.used_before) - passed
                return False, max(1, math.ceil(wait / 1000))
            row.used += 1
            row.expires_ms = row.started_ms + 2 * width
            return True, 0

    def first_block(self, key: str, window: int) -> bool:
        """True once per window for a blocked key, so one audit event is written and not one per refused request."""
        from ..models import RateLimit
        from .db import independent_session
        now = int(self._clock() * 1000)
        with independent_session(self._db) as s:
            return s.execute(update(RateLimit).where(RateLimit.key_hash == self._hash(key), RateLimit.noted_until_ms <= now)
                             .values(noted_until_ms=now + window * 1000)).rowcount == 1

    def reset(self, key: str | None = None) -> None:
        from ..models import RateLimit
        from .db import independent_session
        with independent_session(self._db) as s:
            stmt = delete(RateLimit)
            s.execute(stmt if key is None else stmt.where(RateLimit.key_hash == self._hash(key)))

    def sweep(self, batch: int = 5000) -> int:
        """Remove expired rows. Keys come from client input, so they must not stay for ever."""
        from ..models import RateLimit
        from .db import independent_session
        now = int(self._clock() * 1000)
        try:
            with independent_session(self._db) as s:
                old = (select(RateLimit.key_hash).where(RateLimit.expires_ms < now).limit(batch)
                       .with_for_update(skip_locked=True))
                return s.execute(delete(RateLimit).where(RateLimit.key_hash.in_(old))
                                 .execution_options(synchronize_session=False)).rowcount
        except SQLAlchemyError as exc:
            log.warning("expired rate limits were not removed: %s", type(exc).__name__)
            return 0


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
