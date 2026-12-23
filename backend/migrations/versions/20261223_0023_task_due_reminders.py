"""Due-date reminders for tasks (ADR-073)

Revision ID: 0023
Revises: 0022
Create Date: 2026-12-23 00:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0023"
down_revision: str | None = "0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    for name in ("due_soon_notified_at", "overdue_notified_at"):
        op.add_column("tasks", sa.Column(name, sa.DateTime(timezone=True), nullable=True))
    # Tasks already overdue at upgrade time are not announced all at once.
    op.execute("UPDATE tasks SET overdue_notified_at = now() WHERE due_at <= now()")


def downgrade() -> None:
    for name in ("overdue_notified_at", "due_soon_notified_at"):
        op.drop_column("tasks", name)
