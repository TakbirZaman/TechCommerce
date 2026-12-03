"""Commercial-release hardening tests.

Covers the changes made on the release/v1.0.0-commercial branch:

1. 500 responses never leak tracebacks / internal paths unless DEBUG=true.
2. Admin credentials are configurable (SEED_ADMIN_EMAIL / SEED_ADMIN_PASSWORD)
   instead of being hard-coded to admin@gmail.com / admin123.
3. Admin bootstrap promotion is restricted to ADMIN_BOOTSTRAP_EMAIL.

DATABASE_URL is redirected to a temp file BEFORE importing main so the shipped
./techcommerce.db is never modified. The seed tests run `scripts.seed` in a
subprocess against their own throwaway database.
"""
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

_TEST_DIR = tempfile.mkdtemp(prefix="tc_hardening_")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_TEST_DIR, 'test_hardening.db')}"
# Deterministic bootstrap email for the promotion tests.
os.environ.pop("ADMIN_BOOTSTRAP_EMAIL", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from core.database import Base, SessionLocal, engine  # noqa: E402
from core.models.user import UserRole  # noqa: E402
from core.services import error_reporting  # noqa: E402
from core.services.auth_service import create_user  # noqa: E402
from main import app  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def client():
    Base.metadata.create_all(bind=engine)
    yield TestClient(app)
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def db():
    """Fresh, empty schema for every test (bootstrap logic needs no admin)."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


# ---------------------------------------------------------------------------
# 1. Error responses must not leak internals
# ---------------------------------------------------------------------------


def test_safe_500_body_hides_details_by_default(monkeypatch):
    monkeypatch.delenv("DEBUG", raising=False)
    body = error_reporting.safe_500_body(RuntimeError("psycopg: relation users does not exist"))
    assert body["detail"] == "Internal server error"
    assert "psycopg" not in str(body)
    assert body["error"] == "internal_error"


def test_safe_500_body_includes_details_when_debug(monkeypatch):
    monkeypatch.setenv("DEBUG", "true")
    assert "RuntimeError: boom" in error_reporting.safe_500_body(RuntimeError("boom"))["detail"]


def test_unhandled_exception_returns_no_traceback(client, monkeypatch):
    """A raising route must produce a 500 without a traceback in the body."""
    monkeypatch.delenv("DEBUG", raising=False)

    @app.get("/__hardening_boom__")
    def _boom():
        raise RuntimeError("secret internal path /srv/app/core/db.py line 42")

    try:
        resp = client.get("/__hardening_boom__")
    finally:
        app.router.routes = [
            r for r in app.router.routes if getattr(r, "path", None) != "/__hardening_boom__"
        ]

    assert resp.status_code == 500
    assert resp.json() == {"detail": "Internal server error", "error": "internal_error"}
    assert "Traceback" not in resp.text
    assert "secret internal path" not in resp.text


# ---------------------------------------------------------------------------
# 2. Configurable admin bootstrap promotion
# ---------------------------------------------------------------------------


def test_default_bootstrap_email_is_promoted(db, monkeypatch):
    monkeypatch.delenv("ADMIN_BOOTSTRAP_EMAIL", raising=False)
    user = create_user(db, "admin@gmail.com", "Str0ng-Pass!", "Owner")
    assert user.role == UserRole.ADMIN


def test_unrelated_email_is_not_promoted(db, monkeypatch):
    monkeypatch.setenv("ADMIN_BOOTSTRAP_EMAIL", "owner@shop.example.com")
    user = create_user(db, "random@shopper.example.com", "Str0ng-Pass!", "Shopper")
    assert user.role == UserRole.CUSTOMER


def test_configured_bootstrap_email_is_promoted(db, monkeypatch):
    monkeypatch.setenv("ADMIN_BOOTSTRAP_EMAIL", "owner@shop.example.com")
    user = create_user(db, "owner@shop.example.com", "Str0ng-Pass!", "Owner")
    assert user.role == UserRole.ADMIN


def test_promotion_stops_once_an_admin_exists(db, monkeypatch):
    monkeypatch.delenv("ADMIN_BOOTSTRAP_EMAIL", raising=False)
    assert create_user(db, "admin@gmail.com", "Str0ng-Pass!", "Owner").role == UserRole.ADMIN
    # handle is still cleared: a later registration must not gain admin.
    assert create_user(db, "shopper@example.com", "Str0ng-Pass!", "Shopper").role == UserRole.CUSTOMER


# ---------------------------------------------------------------------------
# 3. Seed honours SEED_ADMIN_* environment variables (subprocess, real CLI)
# ---------------------------------------------------------------------------


def _run_seed(db_path: Path, extra_env: dict) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("SEED_ADMIN", "ADMIN_BOOTSTRAP"))}
    env["DATABASE_URL"] = f"sqlite:///{db_path}"
    env["PYTHONPATH"] = str(PROJECT_ROOT)
    env.update(extra_env)
    return subprocess.run(
        [sys.executable, "-m", "scripts.seed"],
        cwd=str(PROJECT_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=900,
    )


def _users(db_path: Path) -> list[tuple[str, str]]:
    conn = sqlite3.connect(str(db_path))
    try:
        # UserRole is a plain string enum, so SQLite stores the member NAME
        # ("ADMIN"/"CUSTOMER"). Compare case-insensitively.
        return [(email, role.lower()) for email, role in conn.execute("SELECT email, role FROM users")]
    finally:
        conn.close()


def test_seed_creates_admin_from_environment(tmp_path):
    db_path = tmp_path / "seed_env.db"
    result = _run_seed(
        db_path,
        {"SEED_ADMIN_EMAIL": "founder@example.com", "SEED_ADMIN_PASSWORD": "S3cure-Admin-Pass"},
    )
    assert result.returncode == 0, result.stderr[-2000:]

    users = dict(_users(db_path))
    assert "founder@example.com" in users, f"configured admin missing; users={users}"
    assert users["founder@example.com"] == "admin"
    assert "admin@gmail.com" not in users, "legacy demo admin should not be created"
    assert "demo admin password" not in result.stdout.lower()


def test_seed_warns_when_demo_password_used(tmp_path):
    db_path = tmp_path / "seed_demo.db"
    result = _run_seed(db_path, {})
    assert result.returncode == 0, result.stderr[-2000:]

    assert "demo admin password" in result.stdout.lower()
    assert dict(_users(db_path)).get("admin@gmail.com") == "admin"
