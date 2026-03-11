import pytest
from starlette.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.db.models import Base, User
from app.auth.password import get_password_hash
from app.db.base import get_session
from datetime import datetime


@pytest.fixture
def client_with_db():
    """TestClient backed by an in-memory SQLite DB with a test admin user seeded.

    StaticPool is required so the in-memory SQLite database is shared across
    all connections — without it, each new connection in the async test thread
    gets a fresh empty database.
    """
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

    # Seed the test user
    with TestSession() as session:
        user = User(
            username="admin",
            hashed_password=get_password_hash("testpass"),
            is_admin=True,
            is_active=True,
            created_at=datetime.utcnow(),
        )
        session.add(user)
        session.commit()

    # Patch jwt secret so tokens are verifiable
    import app.auth.jwt as jwt_module
    original_settings = jwt_module.auth_settings

    class TestSettings:
        jwt_secret_key = "test-secret"
        jwt_ttl_minutes = 60

    jwt_module.auth_settings = TestSettings()

    def override_get_session():
        with TestSession() as session:
            yield session

    from app.main import app
    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app, raise_server_exceptions=True) as client:
        yield client

    app.dependency_overrides.clear()
    jwt_module.auth_settings = original_settings
    Base.metadata.drop_all(engine)
    engine.dispose()


def test_login_success(client_with_db):
    response = client_with_db.post(
        "/api/auth/login",
        data={"username": "admin", "password": "testpass"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert response.status_code == 200
    assert "access_token" in response.cookies


def test_login_invalid(client_with_db):
    response = client_with_db.post(
        "/api/auth/login",
        data={"username": "admin", "password": "wrongpass"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert response.status_code == 401


def test_login_inactive_user(client_with_db):
    """Inactive user cannot log in even with correct password."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine)
    with TestSession() as session:
        user = User(
            username="inactive",
            hashed_password=get_password_hash("testpass"),
            is_admin=False,
            is_active=False,
            created_at=datetime.utcnow(),
        )
        session.add(user)
        session.commit()

    def override_get_session():
        with TestSession() as session:
            yield session

    from app.main import app
    app.dependency_overrides[get_session] = override_get_session
    with TestClient(app, raise_server_exceptions=True) as client:
        response = client.post(
            "/api/auth/login",
            data={"username": "inactive", "password": "testpass"},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()
    assert response.status_code == 401


def test_health_is_public(client_with_db):
    response = client_with_db.get("/api/health", cookies={})
    assert response.status_code == 200


def test_protected_without_token(client_with_db):
    response = client_with_db.post("/api/crawl", cookies={})
    assert response.status_code == 401


def test_logout_clears_cookie(client_with_db):
    response = client_with_db.post("/api/auth/logout")
    assert response.status_code == 200
    set_cookie = response.headers.get("set-cookie", "")
    assert "access_token" in set_cookie
    assert "max-age=0" in set_cookie.lower() or "expires" in set_cookie.lower()
