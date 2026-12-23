"""Fixed-window rate limiting in PostgreSQL, for hosts with no Redis (ADR-074).

Same contract as ``RedisRateLimiter``. One atomic upsert per hit, so concurrent function
instances count together.
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.db import get_async_engine
from app.core.logging import get_logger
from app.core.rate_limit import RateLimiterUnavailableError, RateLimitResult

logger = get_logger(__name__)

_HIT = text(
    """
    INSERT INTO rate_limit_windows AS w (key, hits, expires_at)
    VALUES (:key, 1, now() + make_interval(secs => :window))
    ON CONFLICT (key) DO UPDATE SET
        hits = CASE WHEN w.expires_at <= now() THEN 1 ELSE w.hits + 1 END,
        expires_at = CASE WHEN w.expires_at <= now()
                          THEN excluded.expires_at ELSE w.expires_at END
    RETURNING hits, ceil(extract(epoch FROM expires_at - now()))::int
    """
)


class PostgresRateLimiter:
    def __init__(self, *, fail_open: bool = False) -> None:
        self._fail_open = fail_open

    async def hit(self, key: str, *, limit: int, window_seconds: int) -> RateLimitResult:
        try:
            async with get_async_engine().begin() as conn:
                row = (await conn.execute(_HIT, {"key": key, "window": window_seconds})).one()
        except (SQLAlchemyError, OSError) as exc:
            logger.warning("rate_limit_unavailable", error_type=type(exc).__name__)
            if not self._fail_open:
                raise RateLimiterUnavailableError() from None
            return RateLimitResult(allowed=True)
        hits, ttl = int(row[0]), int(row[1])
        if hits > limit:
            return RateLimitResult(allowed=False, retry_after_seconds=max(ttl, 1))
        return RateLimitResult(allowed=True)

    async def reset(self, key: str) -> None:
        try:
            async with get_async_engine().begin() as conn:
                await conn.execute(
                    text("DELETE FROM rate_limit_windows WHERE key = :key"), {"key": key}
                )
        except (SQLAlchemyError, OSError) as exc:
            logger.warning("rate_limit_unavailable", error_type=type(exc).__name__)
