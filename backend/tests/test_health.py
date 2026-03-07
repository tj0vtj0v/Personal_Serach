from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_check():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "personalsearch"

def test_health_check_response_structure():
    response = client.get("/api/health")
    data = response.json()
    assert set(data.keys()) == {"status", "service"}
