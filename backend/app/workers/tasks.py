"""Background tasks."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from celery.exceptions import SoftTimeLimitExceeded

from app.core.db import sync_session_scope
from app.core.logging import get_logger
from app.core.storage import get_storage
from app.workers.celery_app import celery_app

logger = get_logger(__name__)

EXTRACT_SOFT_LIMIT_SECONDS = 180


@celery_app.task(name="system.ping")
def ping() -> dict[str, str]:
    """Round-trip check used to verify broker → worker → result backend wiring."""
    return {"status": "ok", "at": datetime.now(UTC).isoformat()}


@celery_app.task(
    name="documents.extract_text",
    soft_time_limit=EXTRACT_SOFT_LIMIT_SECONDS,
    time_limit=EXTRACT_SOFT_LIMIT_SECONDS + 30,
)
def extract_document_text(version_id: str, force: bool = False) -> str:
    from app.services.documents.processing import (
        GENERIC_FAILURE,
        TIMEOUT_FAILURE,
        mark_failed,
        process_version,
    )

    vid = uuid.UUID(version_id)
    try:
        with sync_session_scope() as session:
            status = process_version(session, get_storage(), vid, force=force)
        if status == "READY":
            # Index right away; a failure here never undoes the extracted text.
            _index(vid, force=True)
        return status
    except SoftTimeLimitExceeded:
        message = TIMEOUT_FAILURE
    except Exception:
        logger.exception("document_processing_error", version_id=version_id)
        message = GENERIC_FAILURE
    with sync_session_scope() as session:
        mark_failed(session, vid, message)
    return "FAILED"


def _index(version_id: uuid.UUID, *, force: bool) -> str:
    from app.core.config import get_settings
    from app.services.ai.embeddings import build_embedding_provider
    from app.services.documents.indexing import index_version

    settings = get_settings()
    try:
        with sync_session_scope() as session:
            return index_version(
                session, settings, build_embedding_provider(settings), version_id, force=force
            )
    except Exception:
        logger.exception("document_indexing_error", version_id=str(version_id))
        return "FAILED"


@celery_app.task(name="notifications.send_emails", soft_time_limit=120, time_limit=150)
def send_notification_emails(ids: list[str]) -> dict[str, int]:
    from app.core.config import get_settings
    from app.services.notification_email import send_notification_emails as deliver

    with sync_session_scope() as session:
        return deliver(session, get_settings(), [uuid.UUID(i) for i in ids])


@celery_app.task(
    name="documents.index_version",
    soft_time_limit=EXTRACT_SOFT_LIMIT_SECONDS,
    time_limit=EXTRACT_SOFT_LIMIT_SECONDS + 30,
)
def index_document_version(version_id: str, force: bool = False) -> str:
    return _index(uuid.UUID(version_id), force=force)


@celery_app.task(name="calendar.send_reminders")
def send_meeting_reminders() -> int:
    """Meeting reminders, every minute (scheduled by Celery beat, ADR-070)."""
    from app.core.config import get_settings
    from app.services.meetings import send_due_reminders

    with sync_session_scope() as session:
        return send_due_reminders(session, get_settings().app_timezone)


@celery_app.task(name="tasks.send_due_reminders")
def send_task_reminders() -> int:
    """Due-soon and overdue task reminders (scheduled by Celery beat, ADR-073)."""
    from app.core.config import get_settings
    from app.services.tasks.reminders import send_task_due_reminders

    with sync_session_scope() as session:
        return send_task_due_reminders(session, get_settings().app_timezone)


@celery_app.task(name="maintenance.purge")
def purge_expired_data() -> dict[str, int | bool]:
    """Daily retention clean-up (scheduled by Celery beat, see ``celery_app``)."""
    from app.core.config import get_settings
    from app.services.maintenance import purge

    with sync_session_scope() as session:
        return purge(session, get_storage(), get_settings()).as_dict()
