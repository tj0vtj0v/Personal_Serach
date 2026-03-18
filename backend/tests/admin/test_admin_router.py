"""Admin router tests for FOUND-03 (user management), FOUND-04 (group management), FOUND-05 (source management)."""
import pytest
from datetime import datetime
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.testclient import TestClient

from app.auth.password import get_password_hash
from app.db.models import Base, User


@pytest.fixture
def admin_client():
    """TestClient with in-memory DB, admin user seeded, JWT signed with test-secret.

    StaticPool is required so all connections share the same in-memory SQLite DB —
    without it each new connection gets a fresh empty DB.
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

    with TestSession() as session:
        admin = User(
            username="admin",
            hashed_password=get_password_hash("pass"),
            is_admin=True,
            is_active=True,
            created_at=datetime.utcnow(),
        )
        regular = User(
            username="user",
            hashed_password=get_password_hash("pass"),
            is_admin=False,
            is_active=True,
            created_at=datetime.utcnow(),
        )
        session.add_all([admin, regular])
        session.commit()

    import app.auth.jwt as jwt_module

    original = jwt_module.auth_settings

    class TestJWTSettings:
        jwt_secret_key = "test-secret"
        jwt_ttl_minutes = 60

    jwt_module.auth_settings = TestJWTSettings()

    from app.main import app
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


def test_create_user(admin_client):
    """POST /api/admin/users creates a user (FOUND-03)."""
    client, _ = admin_client
    resp = client.post(
        "/api/admin/users",
        json={"username": "newuser", "password": "secret", "is_admin": False},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["username"] == "newuser"
    assert data["is_admin"] is False
    assert data["is_active"] is True
    assert "id" in data


def test_list_users(admin_client):
    """GET /api/admin/users returns list of users (FOUND-03)."""
    client, _ = admin_client
    resp = client.get("/api/admin/users")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    # Admin and regular user seeded in fixture
    assert len(data) >= 2
    usernames = [u["username"] for u in data]
    assert "admin" in usernames
    assert "user" in usernames


def test_non_admin_forbidden(admin_client):
    """Non-admin gets 403 on admin endpoints (FOUND-03)."""
    client, _ = admin_client
    # Login as non-admin user
    resp = client.post(
        "/api/auth/login",
        data={"username": "user", "password": "pass"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert resp.status_code == 200
    # After non-admin login, cookie is updated — now try admin endpoint
    resp = client.post(
        "/api/admin/users",
        json={"username": "another", "password": "secret", "is_admin": False},
    )
    assert resp.status_code == 403


def test_unauthenticated_forbidden(admin_client):
    """No cookie gets 401 on any admin endpoint (FOUND-03)."""
    client, _ = admin_client
    # Use a fresh client without cookies
    from app.main import app
    from app.db.base import get_session
    _, TestSession = admin_client

    # Create a fresh client that won't have the admin cookie
    fresh_client = TestClient(app, raise_server_exceptions=True)
    # Don't log in — no cookie set
    resp = fresh_client.get("/api/admin/users")
    assert resp.status_code == 401


def test_deactivate_user(admin_client):
    """PATCH /api/admin/users/{id} with is_active=false deactivates a user (FOUND-03)."""
    client, TestSession = admin_client

    # Create a user to deactivate
    resp = client.post(
        "/api/admin/users",
        json={"username": "todeactivate", "password": "pass123", "is_admin": False},
    )
    assert resp.status_code == 201
    user_id = resp.json()["id"]

    # Deactivate the user
    resp = client.patch(f"/api/admin/users/{user_id}", json={"is_active": False})
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False

    # Verify that the deactivated user cannot login (returns 401)
    # Use fresh client (no cookie)
    from app.main import app
    fresh_client = TestClient(app, raise_server_exceptions=True)
    resp = fresh_client.post(
        "/api/auth/login",
        data={"username": "todeactivate", "password": "pass123"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert resp.status_code == 401


def test_create_group(admin_client):
    """POST /api/admin/groups creates a group (FOUND-04)."""
    client, _ = admin_client
    resp = client.post("/api/admin/groups", json={"name": "engineers"})
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "engineers"
    assert "id" in data


def test_add_user_to_group(admin_client):
    """POST /api/admin/groups/{id}/members adds a user to a group (FOUND-04)."""
    client, TestSession = admin_client

    # Create a group
    resp = client.post("/api/admin/groups", json={"name": "devs"})
    assert resp.status_code == 201
    group_id = resp.json()["id"]

    # Create a user
    resp = client.post(
        "/api/admin/users",
        json={"username": "devuser", "password": "pass", "is_admin": False},
    )
    assert resp.status_code == 201
    user_id = resp.json()["id"]

    # Add user to group
    resp = client.post(f"/api/admin/groups/{group_id}/members", json={"user_id": user_id})
    assert resp.status_code == 200

    # Verify membership via DB
    from sqlalchemy import select
    from app.db.models import UserGroup
    with TestSession() as s:
        ug = s.execute(
            select(UserGroup).where(
                UserGroup.user_id == user_id, UserGroup.group_id == group_id
            )
        ).scalar_one_or_none()
        assert ug is not None


def test_remove_user_from_group(admin_client):
    """DELETE /api/admin/groups/{id}/members/{user_id} removes a user from a group (FOUND-04)."""
    client, TestSession = admin_client

    # Create group and user
    resp = client.post("/api/admin/groups", json={"name": "ops"})
    assert resp.status_code == 201
    group_id = resp.json()["id"]

    resp = client.post(
        "/api/admin/users",
        json={"username": "opsuser", "password": "pass", "is_admin": False},
    )
    assert resp.status_code == 201
    user_id = resp.json()["id"]

    # Add user to group
    resp = client.post(f"/api/admin/groups/{group_id}/members", json={"user_id": user_id})
    assert resp.status_code == 200

    # Remove user from group
    resp = client.delete(f"/api/admin/groups/{group_id}/members/{user_id}")
    assert resp.status_code == 200

    # Verify removal
    from sqlalchemy import select
    from app.db.models import UserGroup
    with TestSession() as s:
        ug = s.execute(
            select(UserGroup).where(
                UserGroup.user_id == user_id, UserGroup.group_id == group_id
            )
        ).scalar_one_or_none()
        assert ug is None


def test_register_source(admin_client):
    """POST /api/admin/sources registers a source path (FOUND-05)."""
    client, _ = admin_client
    resp = client.post(
        "/api/admin/sources",
        json={"path": "/mnt/data", "source_type": "local"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["path"] == "/mnt/data"
    assert data["source_type"] == "local"
    assert "id" in data


def test_assign_source_to_user(admin_client):
    """POST /api/admin/sources/{id}/grants with user_id assigns source access to a user (FOUND-05)."""
    client, TestSession = admin_client

    # Create a source
    resp = client.post(
        "/api/admin/sources",
        json={"path": "/mnt/user-data", "source_type": "local"},
    )
    assert resp.status_code == 201
    source_id = resp.json()["id"]

    # Get user id (admin user is id=1)
    resp = client.get("/api/admin/users")
    users = resp.json()
    admin_user = next(u for u in users if u["username"] == "admin")
    user_id = admin_user["id"]

    # Assign source to user
    resp = client.post(
        f"/api/admin/sources/{source_id}/grants",
        json={"user_id": user_id},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["source_id"] == source_id
    assert data["user_id"] == user_id


def test_assign_source_to_group(admin_client):
    """POST /api/admin/sources/{id}/grants with group_id assigns source access to a group (FOUND-05)."""
    client, _ = admin_client

    # Create a source
    resp = client.post(
        "/api/admin/sources",
        json={"path": "/mnt/group-data", "source_type": "local"},
    )
    assert resp.status_code == 201
    source_id = resp.json()["id"]

    # Create a group
    resp = client.post("/api/admin/groups", json={"name": "data-team"})
    assert resp.status_code == 201
    group_id = resp.json()["id"]

    # Assign source to group
    resp = client.post(
        f"/api/admin/sources/{source_id}/grants",
        json={"group_id": group_id},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["source_id"] == source_id
    assert data["group_id"] == group_id


@pytest.mark.skip(reason="Wave 0 stub — implementation pending")
def test_list_grants(admin_client):
    """GET /api/admin/sources/{id}/grants returns list of grants for a source (USER-02)."""
    client, TestSession = admin_client

    # Create a source
    resp = client.post(
        "/api/admin/sources",
        json={"path": "/mnt/grant-list-data", "source_type": "local"},
    )
    assert resp.status_code == 201
    source_id = resp.json()["id"]

    # Create a user
    resp = client.post(
        "/api/admin/users",
        json={"username": "grantlistuser", "password": "pass", "is_admin": False},
    )
    assert resp.status_code == 201
    user_id = resp.json()["id"]

    # Create a grant
    resp = client.post(
        f"/api/admin/sources/{source_id}/grants",
        json={"user_id": user_id},
    )
    assert resp.status_code == 201

    # List grants
    resp = client.get(f"/api/admin/sources/{source_id}/grants")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 1
    assert data[0]["user_id"] == user_id
    assert data[0]["source_id"] == source_id


@pytest.mark.skip(reason="Wave 0 stub — implementation pending")
def test_delete_grant(admin_client):
    """DELETE /api/admin/sources/{id}/grants/{grant_id} removes the grant and returns 204 (USER-02)."""
    client, TestSession = admin_client

    # Create a source
    resp = client.post(
        "/api/admin/sources",
        json={"path": "/mnt/delete-grant-data", "source_type": "local"},
    )
    assert resp.status_code == 201
    source_id = resp.json()["id"]

    # Create a user
    resp = client.post(
        "/api/admin/users",
        json={"username": "deletegrantuser", "password": "pass", "is_admin": False},
    )
    assert resp.status_code == 201
    user_id = resp.json()["id"]

    # Create a grant
    resp = client.post(
        f"/api/admin/sources/{source_id}/grants",
        json={"user_id": user_id},
    )
    assert resp.status_code == 201
    grant_id = resp.json()["id"]

    # Delete the grant
    resp = client.delete(f"/api/admin/sources/{source_id}/grants/{grant_id}")
    assert resp.status_code == 204

    # Verify grant is gone
    resp = client.get(f"/api/admin/sources/{source_id}/grants")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.skip(reason="Wave 0 stub — implementation pending")
def test_patch_source_is_public(admin_client):
    """PATCH /api/admin/sources/{id} with JSON body toggles is_public (USER-02)."""
    client, _ = admin_client

    # Create a source with is_public=False
    resp = client.post(
        "/api/admin/sources",
        json={"path": "/mnt/patch-public-data", "source_type": "local", "is_public": False},
    )
    assert resp.status_code == 201
    source_id = resp.json()["id"]
    assert resp.json()["is_public"] is False

    # Patch to make it public using JSON body
    resp = client.patch(
        f"/api/admin/sources/{source_id}",
        json={"is_public": True},
    )
    assert resp.status_code == 200
    assert resp.json()["is_public"] is True
