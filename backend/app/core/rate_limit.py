"""Request budgets.

Two layers, because they protect different things:

* ``flood_limit`` guards each process against being hammered. It counts in memory, costs
  microseconds and runs on every request.
* ``spend`` protects accounts and claims. Its budget must hold across every worker and
  server, so it is counted in Redis when REDIS_URL is set and in Postgres
  otherwise. Neither store sees an address or a phone number, only a keyed hash.

All stores implement the same exact sliding window: a call is allowed when fewer than
``limit`` calls were allowed in the last ``window`` seconds. Refused calls do not count.
"""

from __future__ import annotations

import hashlib
import hmac
import math
import random
import threading
import time
from collections import OrderedDict, deque
from functools import lru_cache
from typing import Any, Protocol

from fastapi import Request
from sqlalchemy import Engine, create_engine, text

from app.core.client_ip import limiter_identity
from app.core.config import settings
from app.core.errors import AppError
from app.core.logging import get_logger
from app.core.security import read_access_token

logger = get_logger("app.rate_limit")


class Store(Protocol):
    def hit(self, key: str, limit: int, window_seconds: int) -> float:
        """Record a call. Returns 0 when allowed, else the seconds until one would be."""
        ...


class MemoryStore:
    """Per-process window with a bounded number of callers."""

    def __init__(self, max_keys: int = 50_000) -> None:
        self._hits: OrderedDict[str, deque[float]] = OrderedDict()
        self._max_keys = max_keys
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window_seconds: int) -> float:
        now = time.monotonic()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            self._hits.move_to_end(key)
            while hits and hits[0] <= now - window_seconds:
                hits.popleft()
            if len(hits) >= limit:
                return hits[0] + window_seconds - now
            hits.append(now)
            while len(self._hits) > self._max_keys:
                self._hits.popitem(last=False)
            return 0.0


# The upsert takes the row lock, so concurrent callers are counted one after another and
# the WHERE clause always sees the latest list. No row comes back when the call is refused.
_PG_HIT = text("""
    INSERT INTO rate_hits AS r (key, hits, expires_at)
    VALUES (:key, ARRAY[clock_timestamp()], now() + make_interval(secs => :window))
    ON CONFLICT (key) DO UPDATE SET
        hits = ARRAY(
            SELECT h FROM unnest(r.hits) AS h
            WHERE h > clock_timestamp() - make_interval(secs => :window)
        ) || clock_timestamp(),
        expires_at = now() + make_interval(secs => :window)
    WHERE (
        SELECT count(*) FROM unnest(r.hits) AS h
        WHERE h > clock_timestamp() - make_interval(secs => :window)
    ) < :limit
    RETURNING 1
    """)
_PG_RETRY = text("""
    SELECT extract(epoch FROM min(h) + make_interval(secs => :window) - clock_timestamp())
    FROM rate_hits AS r, unnest(r.hits) AS h
    WHERE r.key = :key AND h > clock_timestamp() - make_interval(secs => :window)
    """)
_PG_SWEEP = text("""
    DELETE FROM rate_hits WHERE key IN (
        SELECT key FROM rate_hits WHERE expires_at < now() LIMIT 500 FOR UPDATE SKIP LOCKED
    )
    """)
_SWEEP_PROBABILITY = 0.01


class PostgresStore:
    """Shared window in an unlogged table, on its own small connection pool.

    The separate pool matters: a request may already hold a main-pool connection, and
    waiting for a second one from the same pool can deadlock a busy server.
    """

    def __init__(self, engine: Engine | None = None) -> None:
        self._engine = engine or _limiter_engine()

    def hit(self, key: str, limit: int, window_seconds: int) -> float:
        params = {"key": key, "limit": limit, "window": window_seconds}
        with self._engine.connect() as connection:
            if connection.scalar(_PG_HIT, params) is not None:
                if random.random() < _SWEEP_PROBABILITY:  # noqa: S311 - not security
                    connection.execute(_PG_SWEEP)
                return 0.0
            wait = connection.scalar(_PG_RETRY, params)
            return max(float(wait or 0), 0.001)


def _limiter_engine() -> Engine:
    from app.db.session import connect_args

    return create_engine(
        settings.database_url,
        isolation_level="AUTOCOMMIT",
        pool_pre_ping=True,
        pool_size=3,
        max_overflow=5,
        pool_timeout=2,
        connect_args=connect_args(2_000),
    )


_REDIS_HIT = """
local t = redis.call('TIME')
local now = t[1] * 1000000 + t[2]
local window = ARGV[2] * 1000000
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window)
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[1]) then
    local first = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
    return math.max(1, math.ceil((first[2] + window - now) / 1000))
end
redis.call('ZADD', KEYS[1], now, ARGV[3])
redis.call('PEXPIRE', KEYS[1], ARGV[2] * 1000)
return 0
"""


class RedisStore:
    """Shared window in a Redis sorted set, checked and updated by one script."""

    def __init__(self, url: str) -> None:
        import redis

        self._client: Any = redis.Redis.from_url(
            url, socket_timeout=0.5, socket_connect_timeout=0.5
        )
        self._script: Any = self._client.register_script(_REDIS_HIT)

    def hit(self, key: str, limit: int, window_seconds: int) -> float:
        member = f"{time.time_ns()}-{random.getrandbits(48):x}"  # noqa: S311 - only unique
        wait_ms = self._script(keys=[f"rate:{key}"], args=[limit, window_seconds, member])
        return int(wait_ms) / 1000


class FallbackStore:
    """Try each store in turn. A budget is never skipped because a store is down."""

    def __init__(self, stores: list[Store]) -> None:
        self._stores = stores

    def hit(self, key: str, limit: int, window_seconds: int) -> float:
        for store in self._stores[:-1]:
            try:
                return store.hit(key, limit, window_seconds)
            except Exception as exc:  # noqa: BLE001 - whatever broke, the budget still holds
                logger.error(
                    "rate_store_unavailable",
                    extra={"extra_fields": {"store": type(store).__name__}},
                    exc_info=exc,
                )
        return self._stores[-1].hit(key, limit, window_seconds)


@lru_cache
def shared_store() -> Store:
    stores: list[Store] = [PostgresStore(), MemoryStore()]
    if settings.redis_url:
        stores.insert(0, RedisStore(settings.redis_url))
    return FallbackStore(stores)


_memory = MemoryStore()


def hashed_key(scope: str, identity: str) -> str:
    """Keyed, so the table cannot be reversed by hashing every phone number."""
    digest = hmac.new(
        settings.proof_pepper.encode(), f"{scope}:{identity}".encode(), hashlib.sha256
    )
    return f"{scope}:{digest.hexdigest()[:40]}"


def _refuse(wait_seconds: float) -> None:
    seconds = max(1, math.ceil(wait_seconds))
    raise AppError(
        "RATE_LIMITED",
        "Too many requests, please slow down",
        headers={"Retry-After": str(seconds)},
        retry_after_s=seconds,
    )


# Calls and seconds per scope: docs/CONTRACT.md section 12.
_BUDGETS: dict[str, tuple[int, int]] = {
    "account": (10, 600),
    "account_ip": (60, 600),
    "claim": (20, 3600),
    "handover": (30, 600),
    "presence": (60, 60),
    "listing": (30, 3600),
    "media": (60, 3600),
    "message": (60, 600),
    "complaint": (5, 3600),
    "complaint_ip": (30, 3600),
    "paid": (10, 86400),
    "invoice": (60, 3600),
    "invoice_check": (60, 3600),
    "draft": (settings.ai_daily_limit_per_user, 86400),
    "draft_total": (settings.ai_daily_limit_total, 86400),
    "ask": (settings.ai_daily_limit_per_user, 86400),
    "ask_total": (settings.ai_daily_limit_total, 86400),
}
_ANONYMOUS_PER_MINUTE = 300
_SIGNED_IN_PER_MINUTE = 600
_SHOPS_PER_MINUTE = 60


def spend(scope: str, identity: object) -> None:
    """Count one call against a shared budget, or refuse it with RATE_LIMITED."""
    if not settings.rate_limit_enabled:
        return
    times, seconds = _BUDGETS[scope]
    wait = shared_store().hit(hashed_key(scope, str(identity)), times, seconds)
    if wait > 0:
        _refuse(wait)


def network(request: Request) -> str:
    """Where a call comes from, as a keyed hash that may be stored."""
    return hashed_key("network", limiter_identity(request))


def account_attempt(request: Request, identifier: object = None) -> None:
    """Sign-up, login, codes: a budget per address and a tighter one per account."""
    spend("account_ip", limiter_identity(request))
    if identifier is not None:
        spend("account", identifier)


def shops_limit(request: Request, user_id: object | None) -> None:
    """So that the list of all shops cannot simply be copied (contract 19.2). Members count
    for themselves: a whole town may share the address of its mobile network."""
    if not settings.rate_limit_enabled:
        return
    who = f"user:{user_id}" if user_id else f"ip:{limiter_identity(request)}"
    wait = _memory.hit(f"shops:{who}", _SHOPS_PER_MINUTE, 60)
    if wait > 0:
        _refuse(wait)


def live_limit(identity: str) -> None:
    """New live lines from one address. A whole town may share it, so the number is high."""
    if not settings.rate_limit_enabled:
        return
    wait = _memory.hit(f"live:{identity}", _ANONYMOUS_PER_MINUTE, 60)
    if wait > 0:
        _refuse(wait)


async def flood_limit(request: Request) -> None:
    """Per-process budget for everything: by account when signed in, else by address."""
    if not settings.rate_limit_enabled:
        return
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    claims = read_access_token(token) if scheme.lower() == "bearer" else None
    if claims:
        key, limit = f"user:{claims.user_id}", _SIGNED_IN_PER_MINUTE
    else:
        key, limit = f"ip:{limiter_identity(request)}", _ANONYMOUS_PER_MINUTE
    wait = _memory.hit(key, limit, 60)
    if wait > 0:
        _refuse(wait)
