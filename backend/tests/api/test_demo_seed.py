"""`python -m app.cli bootstrap-demo` / `seed-demo`: demo company data."""

from __future__ import annotations

import pytest

from app import cli
from tests.conftest import Factory

PASSWORD = "Demo-Company-Pass-2026"


def test_skipped_unless_enabled(db: Factory, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DEMO_SEED", raising=False)
    assert cli.main(["bootstrap-demo"]) == 0
    assert db.scalar("SELECT count(*) FROM users") == 0


def test_creates_company_once(db: Factory, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEMO_SEED", "true")
    monkeypatch.setenv("DEMO_SEED_PASSWORD", PASSWORD)
    assert cli.main(["bootstrap-demo"]) == 0
    users = db.scalar("SELECT count(*) FROM users")
    assert users >= 30
    assert db.scalar("SELECT count(*) FROM employee_hr_profiles") == users
    assert db.scalar("SELECT count(*) FROM tasks") > 0
    assert db.scalar("SELECT count(*) FROM attendance_records") > 0
    assert db.scalar("SELECT count(*) FROM announcements") > 0

    assert cli.main(["bootstrap-demo"]) == 0  # next restart: no duplicates
    assert db.scalar("SELECT count(*) FROM users") == users


def test_weak_password_is_refused(db: Factory, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEMO_SEED", "true")
    monkeypatch.setenv("DEMO_SEED_PASSWORD", "short")
    assert cli.main(["bootstrap-demo"]) == 0  # never stops start-up
    assert db.scalar("SELECT count(*) FROM users") == 0
