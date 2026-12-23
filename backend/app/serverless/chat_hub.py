"""Chat wake-ups through PostgreSQL, for hosts with no Redis (ADR-074).

The long-poll of ADR-062, checking the user's version every couple of seconds.
"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import Iterable

from sqlalchemy import text

from app.core.db import get_async_engine
from app.core.logging import get_logger

logger = get_logger(__name__)

POLL_SECONDS = 2.0

_BUMP = text(
    "INSERT INTO chat_versions AS v (user_id, version) VALUES (:user_id, 1) "
    "ON CONFLICT (user_id) DO UPDATE SET version = v.version + 1"
)
_READ = text("SELECT version FROM chat_versions WHERE user_id = :user_id")


class PostgresChatHub:
    async def notify(self, user_ids: Iterable[uuid.UUID]) -> None:
        # Sorted, so two senders never lock the same rows in opposite order.
        rows = [{"user_id": u} for u in sorted({str(i) for i in user_ids})]
        if not rows:
            return
        try:
            async with get_async_engine().begin() as conn:
                await conn.execute(_BUMP, rows)
        except Exception as exc:
            logger.warning("chat_notify_failed", error_type=type(exc).__name__)

    async def _version(self, user_id: uuid.UUID) -> int:
        async with get_async_engine().connect() as conn:
            return int(await conn.scalar(_READ, {"user_id": str(user_id)}) or 0)

    async def wait(self, user_id: uuid.UUID, since: int, wait_seconds: float) -> int:
        deadline = time.monotonic() + wait_seconds
        while True:
            current = await self._version(user_id)
            remaining = deadline - time.monotonic()
            if current != since or remaining <= 0:
                return current
            await asyncio.sleep(min(POLL_SECONDS, remaining))

    async def aclose(self) -> None:
        return None
