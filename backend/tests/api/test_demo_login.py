"""One-click, read-only demo sign-in (ADR-075)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.demo import DEMO_EMAIL
from app.core.rate_limit import InMemoryRateLimiter
from app.main import create_app
from app.services.demo_seed import ensure_demo_viewer
from tests.conftest import BACKEND_OPTIONS, TEST_PASSWORD, Factory, make_settings

URL = "/api/v1/auth/demo"


def _client(enabled: bool) -> TestClient:
    app: FastAPI = create_app(make_settings(demo_login_enabled=enabled))
    app.state.rate_limiter = InMemoryRateLimiter()
    return TestClient(app, raise_server_exceptions=False, backend_options=BACKEND_OPTIONS)


def _viewer(db: Factory) -> None:
    with Session(db.engine) as session:
        ensure_demo_viewer(session)
        ensure_demo_viewer(session)  # safe to run on every build
        session.commit()


def test_demo_sign_in_is_off_unless_switched_on(db: Factory) -> None:
    _viewer(db)
    with _client(False) as client:
        assert client.get(URL).json() == {"enabled": False}
        assert client.post(URL).status_code == 404


def test_the_demo_visitor_can_look_but_change_nothing(db: Factory) -> None:
    _viewer(db)
    with _client(True) as client:
        assert client.get(URL).json() == {"enabled": True}
        response = client.post(URL)
        assert response.status_code == 200, response.text
        assert response.json()["user"]["email"] == DEMO_EMAIL
        headers = {"X-CSRF-Token": client.cookies.get("orbit_csrf") or ""}
        assert client.get("/api/v1/tasks").status_code == 200

        blocked = client.post("/api/v1/tasks", json={"title": "x"}, headers=headers)
        assert blocked.status_code == 403, blocked.text
        assert blocked.json()["error"]["code"] == "demo_read_only"
        changed = client.post(
            "/api/v1/auth/change-password",
            json={"current_password": "a", "new_password": "Another-Passw0rd-2026"},
            headers=headers,
        )
        assert changed.json()["error"]["code"] == "demo_read_only"
        assert client.post("/api/v1/auth/refresh", headers=headers).status_code == 200
        headers = {"X-CSRF-Token": client.cookies.get("orbit_csrf") or ""}
        assert client.post("/api/v1/auth/logout", headers=headers).status_code == 204


def test_the_demo_account_has_no_password_and_stops_working_when_switched_off(
    db: Factory,
) -> None:
    _viewer(db)
    with _client(True) as client:
        assert client.post(URL).status_code == 200
        assert (
            client.post(
                "/api/v1/auth/login", json={"email": DEMO_EMAIL, "password": TEST_PASSWORD}
            ).status_code
            == 401
        )
        token = client.cookies.get("orbit_access")
    with _client(False) as off:
        denied = off.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert denied.status_code == 401
