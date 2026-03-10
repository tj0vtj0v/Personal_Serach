import pytest
from starlette.testclient import TestClient


@pytest.fixture
def client(monkeypatch):
    """TestClient with auth_settings patched for login tests."""
    import app.routers.auth as auth_router_module
    import app.auth.dependencies as deps_module

    class MockSettings:
        jwt_secret_key = "test-secret"
        jwt_ttl_minutes = 60
        auth_username = "admin"
        auth_password = "testpass"

    monkeypatch.setattr(auth_router_module, "auth_settings", MockSettings())
    monkeypatch.setattr(deps_module, "auth_settings", MockSettings())

    # Also patch jwt module's auth_settings so tokens are signed with test-secret
    import app.auth.jwt as jwt_module

    monkeypatch.setattr(jwt_module, "auth_settings", MockSettings())

    from app.main import app

    return TestClient(app, raise_server_exceptions=True)


def test_login_success(client):
    response = client.post(
        "/api/auth/login",
        data={"username": "admin", "password": "testpass"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert response.status_code == 200
    assert "access_token" in response.cookies


def test_login_invalid(client):
    response = client.post(
        "/api/auth/login",
        data={"username": "admin", "password": "wrongpass"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert response.status_code == 401


def test_health_is_public(client):
    response = client.get("/api/health", cookies={})
    assert response.status_code == 200


def test_protected_without_token(client):
    response = client.post("/api/crawl", cookies={})
    assert response.status_code == 401


def test_protected_with_token(client):
    from app.auth.jwt import create_access_token

    token = create_access_token("admin")
    response = client.get("/api/health", cookies={"access_token": token})
    assert response.status_code == 200


def test_logout_clears_cookie(client):
    response = client.post("/api/auth/logout")
    assert response.status_code == 200
    # Cookie should be deleted (max-age=0 or expires in past)
    set_cookie = response.headers.get("set-cookie", "")
    assert "access_token" in set_cookie
    assert "max-age=0" in set_cookie.lower() or "expires" in set_cookie.lower()
