"""Tests for indexer FastAPI router — INDX-03, INDX-06."""
import json
import pytest
from datetime import datetime
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from app.main import app
from app.auth.dependencies import get_current_user
from app.db.models import Base, User, Source
from app.auth.password import get_password_hash


class _FakeUser:
    """Minimal stand-in for User to satisfy get_current_user override."""
    id = 1
    username = "testuser"
    is_active = True
    is_admin = False


def _mock_user():
    """Return a fake authenticated user — bypasses JWT and DB lookup."""
    return _FakeUser()


@pytest.fixture()
def client():
    """TestClient with get_current_user overridden to skip auth."""
    app.dependency_overrides[get_current_user] = _mock_user
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def client_with_db():
    """TestClient with in-memory DB, admin user seeded, JWT signed with test-secret."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def set_pragmas(dbapi_conn, _):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine)

    with TestSession() as session:
        admin = User(
            username="admin",
            hashed_password=get_password_hash("pass"),
            is_admin=True,
            is_active=True,
            created_at=datetime.utcnow(),
        )
        session.add(admin)
        session.commit()

    import app.auth.jwt as jwt_module

    original = jwt_module.auth_settings

    class TestJWTSettings:
        jwt_secret_key = "test-secret"
        jwt_ttl_minutes = 60

    jwt_module.auth_settings = TestJWTSettings()

    from app.db.base import get_session

    def override_session():
        with TestSession() as s:
            yield s

    app.dependency_overrides[get_session] = override_session
    client = TestClient(app, raise_server_exceptions=True)

    # Login as admin to get cookie
    resp = client.post(
        "/api/auth/login",
        data={"username": "admin", "password": "pass"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert resp.status_code == 200

    yield client, TestSession

    app.dependency_overrides.clear()
    jwt_module.auth_settings = original
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_manual_trigger(client):
    """INDX-03: POST /api/index/run returns 202 and triggers background indexing."""
    response = client.post("/api/index/run")
    assert response.status_code == 202
    data = response.json()
    assert data["status"] == "accepted"


def test_status_endpoint(client):
    """INDX-06: GET /api/index/status returns per-source last_run, file_counts, errors."""
    response = client.get("/api/index/status")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    # If there are any entries, verify structure
    for entry in data:
        assert "source_id" in entry
        assert "is_running" in entry
        assert "last_run" in entry
        assert "processed" in entry
        assert "skipped" in entry
        assert "errors" in entry


def test_store_ssh_credentials(client_with_db, tmp_path, monkeypatch):
    """POST /admin/sources/{id}/ssh-credentials returns 204 and writes credentials file."""
    import app.routers.admin as admin_mod
    monkeypatch.setattr(admin_mod, "_CREDS_FILE", tmp_path / "ssh_credentials.json")

    client, TestSession = client_with_db

    # Create a source first
    resp = client.post(
        "/api/admin/sources",
        json={"path": "/remote/data", "source_type": "ssh"},
    )
    assert resp.status_code == 201
    source_id = resp.json()["id"]

    # POST credentials
    resp = client.post(
        f"/api/admin/sources/{source_id}/ssh-credentials",
        json={
            "host": "192.168.1.10",
            "port": 22,
            "username": "alice",
            "key_path": None,
            "password": "secret",
        },
    )
    assert resp.status_code == 204

    # Assert file written with correct content
    creds_file = tmp_path / "ssh_credentials.json"
    assert creds_file.exists()
    data = json.loads(creds_file.read_text())
    assert str(source_id) in data
    entry = data[str(source_id)]
    assert entry["host"] == "192.168.1.10"
    assert entry["port"] == 22
    assert entry["username"] == "alice"
    assert entry["key_path"] is None
    assert entry["password"] == "secret"


def test_ssh_credentials_source_not_found(client_with_db, tmp_path, monkeypatch):
    """POST /admin/sources/{id}/ssh-credentials returns 404 for non-existent source_id."""
    import app.routers.admin as admin_mod
    monkeypatch.setattr(admin_mod, "_CREDS_FILE", tmp_path / "ssh_credentials.json")

    client, _ = client_with_db

    resp = client.post(
        "/api/admin/sources/99999/ssh-credentials",
        json={
            "host": "192.168.1.10",
            "port": 22,
            "username": "alice",
        },
    )
    assert resp.status_code == 404
