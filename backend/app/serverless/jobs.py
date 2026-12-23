"""Background work without a worker process (ADR-074).

Jobs queued while a request is handled run before its response is sent: a serverless function
may be frozen as soon as it has answered, so nothing can be left for later.
"""

from __future__ import annotations

from collections.abc import Callable
from contextvars import ContextVar

import anyio
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.logging import get_logger

logger = get_logger(__name__)

Job = Callable[[], object]

_pending: ContextVar[list[Job] | None] = ContextVar("orbit_pending_jobs", default=None)


def _run(job: Job) -> None:
    try:
        job()
    except Exception:
        logger.exception("inline_job_failed")


def defer(job: Job) -> None:
    """Run ``job`` before the current response; immediately when there is no request."""
    queue = _pending.get()
    if queue is None:
        _run(job)
    else:
        queue.append(job)


class InlineJobsMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        queue: list[Job] = []
        token = _pending.set(queue)

        async def flush() -> None:
            while queue:
                await anyio.to_thread.run_sync(_run, queue.pop(0))

        async def send_after_jobs(message: Message) -> None:
            if message["type"] == "http.response.start":
                await flush()
            await send(message)

        try:
            await self.app(scope, receive, send_after_jobs)
            await flush()  # queued while a streamed response was being produced
        finally:
            _pending.reset(token)
