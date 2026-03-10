from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_check():
    """GET /api/health with no auth token returns 200 and correct body."""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "personalsearch"


def test_health_response_structure():
    """Response JSON has exactly the expected keys."""
    response = client.get("/api/health")
    data = response.json()
    assert set(data.keys()) == {"status", "service"}


def test_health_no_auth_token():
    """GET /api/health with an invalid Bearer token still returns 200 (public route)."""
    response = client.get("/api/health", headers={"Authorization": "Bearer invalid_token"})
    assert response.status_code == 200
