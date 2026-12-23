"""Due-date reminders for open tasks (ADR-073), run by Celery beat.

Each task is reminded once shortly before its due time and once after it passes. Moving the due
time arms both again (see ``update_task``).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.identity import User
from app.models.task import OPEN_TASK_STATUSES, Task, TaskAssignee
from app.services import notifications
from app.services.meetings import MONTHS

DUE_SOON_WINDOW = timedelta(hours=24)
# Bounds one run's transaction; the rest follows on the next run.
BATCH = 200


def _recipients(session: Session, task: Task) -> list[uuid.UUID]:
    """The active assignees, or the creator while nobody is assigned."""
    assigned = session.scalars(
        select(TaskAssignee.user_id).where(TaskAssignee.task_id == task.id)
    ).all()
    return list(
        session.scalars(
            select(User.id).where(
                User.id.in_(assigned or [task.created_by]),
                User.is_active,
                User.deleted_at.is_(None),
            )
        )
    )


def send_task_due_reminders(session: Session, timezone: str) -> int:
    """Notifies about tasks that became due soon or overdue. The caller commits."""
    now: datetime = session.execute(select(func.now())).scalar_one()
    zone = ZoneInfo(timezone)
    stages = (
        (
            "งานใกล้ครบกำหนด",
            Task.due_soon_notified_at,
            (Task.due_at > now, Task.due_at <= now + DUE_SOON_WINDOW),
        ),
        ("งานเลยกำหนด", Task.overdue_notified_at, (Task.due_at <= now,)),
    )
    count = 0
    for heading, marker, window in stages:
        tasks = session.scalars(
            select(Task)
            .where(
                Task.deleted_at.is_(None),
                Task.status.in_(OPEN_TASK_STATUSES),
                marker.is_(None),
                *window,
            )
            .order_by(Task.due_at)
            .limit(BATCH)
            .with_for_update(skip_locked=True)
        ).all()
        for task in tasks:
            assert task.due_at is not None  # noqa: S101 - guaranteed by the query
            due = task.due_at.astimezone(zone)
            for user_id in _recipients(session, task):
                notifications.task_due(
                    session,
                    user_id,
                    task_id=task.id,
                    title=f"{heading}: {task.title}",
                    body=f"กำหนดส่ง {due.day} {MONTHS[due.month - 1]} {due:%H:%M}",
                )
            # A reminder is not an edit: keep ``updated_at`` as it was.
            session.execute(
                update(Task)
                .where(Task.id == task.id)
                .values({marker: now, Task.updated_at: Task.updated_at})
            )
        count += len(tasks)
    return count
