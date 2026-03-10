from fastapi.testclient import TestClient
from app.main import app
from app.auth.dependencies import get_current_user


def _mock_get_current_user():
    return "admin"


client = TestClient(app)


def test_health_check():
    app.dependency_overrides[get_current_user] = _mock_get_current_user
    try:
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["service"] == "personalsearch"
    finally:
        app.dependency_overrides.pop(get_current_user, None)


def test_health_check_response_structure():
    app.dependency_overrides[get_current_user] = _mock_get_current_user
    try:
        response = client.get("/api/health")
        data = response.json()
        assert set(data.keys()) == {"status", "service"}
    finally:
        app.dependency_overrides.pop(get_current_user, None)
