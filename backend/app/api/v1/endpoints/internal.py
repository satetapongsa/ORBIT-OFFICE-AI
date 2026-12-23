"""Scheduled work, triggered over HTTP where there is no scheduler process (ADR-074)."""

from __future__ import annotations

import hmac
from typing import Annotated, Literal

import anyio
from fastapi import APIRouter, Depends, Header

from app.api.deps import get_app_settings
from app.core.config import Settings
from app.core.errors import NotFoundError

router = APIRouter(prefix="/internal", tags=["internal"])


def _run(settings: Settings, daily: bool) -> dict[str, int]:
    from app.core.db import sync_session_scope
    from app.core.storage import get_storage
    from app.services.maintenance import purge
    from app.services.meetings import send_due_reminders
    from app.services.tasks.reminders import send_task_due_reminders

    with sync_session_scope() as session:
        meetings = send_due_reminders(session, settings.app_timezone)
    with sync_session_scope() as session:
        tasks = send_task_due_reminders(session, settings.app_timezone)
    if daily:
        with sync_session_scope() as session:
            purge(session, get_storage(), settings)
    return {"meetings": meetings, "tasks": tasks}


@router.get("/cron", summary="Run reminders and the daily clean-up (CRON_SECRET)")
async def cron(
    job: Literal["reminders", "daily"] = "reminders",
    settings: Settings = Depends(get_app_settings),
    authorization: Annotated[str | None, Header()] = None,
) -> dict[str, int]:
    expected = settings.cron_secret
    supplied = (authorization or "").removeprefix("Bearer ")
    # Without a secret, or with a wrong one, the route does not exist.
    if expected is None or not hmac.compare_digest(
        supplied.encode(), expected.get_secret_value().encode()
    ):
        raise NotFoundError("ไม่พบรายการ")
    return await anyio.to_thread.run_sync(_run, settings, job == "daily")
