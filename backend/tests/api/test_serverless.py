"""Serverless hosting: no worker, Redis or object storage (ADR-074)."""

from __future__ import annotations

import io
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.db import get_sync_engine
from app.core.errors import ServiceUnavailableError
from app.main import create_app
from app.serverless.chat_hub import PostgresChatHub
from app.serverless.rate_limit import PostgresRateLimiter
from app.serverless.storage import DatabaseStorage
from app.services.reports import export
from tests.conftest import BACKEND_OPTIONS, TEST_PASSWORD, Factory, make_settings

SECRET = "cron-secret-for-tests-0123456789abcdef"


@pytest.fixture
def client(db: Factory, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("SERVERLESS", "true")
    monkeypatch.setenv("CRON_SECRET", SECRET)
    from app.core.config import get_settings
    from app.core.storage import get_storage

    get_settings.cache_clear()
    get_storage.cache_clear()
    with TestClient(create_app(make_settings()), backend_options=BACKEND_OPTIONS) as c:
        yield c
    get_settings.cache_clear()
    get_storage.cache_clear()
    get_sync_engine().dispose()


def sign_in(client: TestClient, db: Factory) -> dict[str, str]:
    db.user("sl@example.com", ["EMPLOYEE"])
    response = client.post(
        "/api/v1/auth/login", json={"email": "sl@example.com", "password": TEST_PASSWORD}
    )
    assert response.status_code == 200, response.text
    return {"X-CSRF-Token": client.cookies.get("orbit_csrf") or ""}


def test_serverless_shrinks_uploads_to_what_the_host_accepts() -> None:
    assert make_settings(serverless=True).upload_max_bytes == 4 * 1024 * 1024
    assert make_settings(serverless=False).upload_max_bytes == 25 * 1024 * 1024


def test_files_are_kept_in_the_database(db: Factory) -> None:
    storage = DatabaseStorage()
    storage.put_object("t/1", io.BytesIO(b"hello"), content_type="text/plain", sha256="x")
    storage.put_object("t/1", io.BytesIO(b"again"), content_type="text/plain", sha256="x")
    assert b"".join(storage.open_object("t/1")) == b"again"
    target = io.BytesIO()
    storage.download_to("t/1", target)
    assert target.read() == b"again"
    assert [(o.key, o.size) for o in storage.iter_objects("t/")] == [("t/1", 5)]
    storage.delete_object("t/1")
    with pytest.raises(FileNotFoundError):
        storage.open_object("t/1")


def test_rate_limit_and_chat_versions_are_shared_through_the_database(
    client: TestClient,
) -> None:
    limiter, hub, user = PostgresRateLimiter(), PostgresChatHub(), uuid.uuid4()

    async def scenario() -> None:
        key = f"k:{uuid.uuid4()}"
        allowed = [(await limiter.hit(key, limit=2, window_seconds=60)).allowed for _ in range(3)]
        assert allowed == [True, True, False]
        await limiter.reset(key)
        assert (await limiter.hit(key, limit=2, window_seconds=60)).allowed
        assert await hub.wait(user, 0, 0.0) == 0
        await hub.notify([user, user])
        assert await hub.wait(user, 0, 5.0) == 1

    assert client.portal is not None
    client.portal.call(scenario)


def test_an_attachment_is_stored_and_read_back_without_outside_services(
    client: TestClient, db: Factory
) -> None:
    headers = sign_in(client, db)
    ticket = client.post(
        "/api/v1/tickets",
        json={"title": "จอดับ", "description": "เปิดไม่ติด", "category": "COMPUTER"},
        headers=headers,
    )
    assert ticket.status_code == 201, ticket.text
    base = f"/api/v1/tickets/{ticket.json()['id']}/attachments"
    uploaded = client.post(base, files={"file": ("a.txt", b"hello", "text/plain")}, headers=headers)
    assert uploaded.status_code == 201, uploaded.text
    listed: Any = client.get(base).json()
    assert client.get(f"{base}/{listed[0]['id']}/download").content == b"hello"


def test_a_document_is_processed_before_the_upload_is_answered(
    client: TestClient, db: Factory
) -> None:
    headers = sign_in(client, db)
    created = client.post(
        "/api/v1/documents",
        data={"title": "คู่มือ"},
        files={"file": ("a.txt", "ข้อความ".encode(), "text/plain")},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    detail = client.get(f"/api/v1/documents/{created.json()['id']}").json()
    assert detail["current_version"]["processing_status"] == "READY", detail


def test_the_scheduler_route_needs_its_secret_and_sends_reminders(
    client: TestClient, db: Factory
) -> None:
    headers = sign_in(client, db)
    due = (datetime.now(UTC) + timedelta(hours=2)).isoformat()
    created = client.post("/api/v1/tasks", json={"title": "ด่วน", "due_at": due}, headers=headers)
    assert created.status_code == 201, created.text
    url = "/api/v1/internal/cron"
    assert client.get(url).status_code == 404
    assert client.get(url, headers={"Authorization": "Bearer wrong"}).status_code == 404
    ran = client.get(url, params={"job": "daily"}, headers={"Authorization": f"Bearer {SECRET}"})
    assert ran.status_code == 200, ran.text
    assert ran.json() == {"meetings": 0, "tasks": 1}


def test_pdf_without_system_libraries_is_a_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    import sys

    monkeypatch.setitem(sys.modules, "weasyprint", None)
    monkeypatch.setattr(export, "to_html", lambda _r: "<p></p>")
    with pytest.raises(ServiceUnavailableError):
        export.to_pdf(None)  # type: ignore[arg-type]
