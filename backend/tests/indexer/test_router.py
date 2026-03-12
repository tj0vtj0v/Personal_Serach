"""Tests for indexer FastAPI router — INDX-03, INDX-06."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.auth.dependencies import get_current_user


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
