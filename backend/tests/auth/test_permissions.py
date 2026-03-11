"""Tests for PermissionFilteredQuery — USER-01 access control enforcement.

Tests are direct unit tests against an in-memory SQLite DB.
No FastAPI TestClient needed — PermissionFilteredQuery is instantiated directly
using the make_pfq helper that bypasses Depends() injection.
"""
from datetime import datetime

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import Base, Group, Source, SourceGrant, User, UserGroup
from app.auth.permissions import PermissionFilteredQuery


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="function")
def db_engine():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def set_pragmas(dbapi_conn, _):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture(scope="function")
def db_session(db_engine):
    SessionFactory = sessionmaker(bind=db_engine)
    s = SessionFactory()
    yield s
    s.close()


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------


def make_pfq(user: User, session: Session) -> PermissionFilteredQuery:
    """Instantiate PermissionFilteredQuery without FastAPI DI."""
    pfq = object.__new__(PermissionFilteredQuery)
    pfq._user = user
    pfq._session = session
    pfq._cached = None
    return pfq


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_allowed_source_ids_direct_grant(db_session):
    """User with a direct SourceGrant sees that source_id in the allowed list (USER-01)."""
    source = Source(path="/data/docs", created_at=datetime.utcnow())
    user = User(
        username="alice",
        hashed_password="x",
        is_admin=False,
        created_at=datetime.utcnow(),
    )
    db_session.add_all([source, user])
    db_session.commit()
    db_session.refresh(source)
    db_session.refresh(user)

    grant = SourceGrant(source_id=source.id, user_id=user.id)
    db_session.add(grant)
    db_session.commit()

    pfq = make_pfq(user, db_session)
    assert source.id in pfq.allowed_source_ids


def test_allowed_source_ids_via_group(db_session):
    """User in a group with a SourceGrant sees the source_id via group membership (USER-01)."""
    source = Source(path="/data/group-docs", created_at=datetime.utcnow())
    user = User(
        username="bob",
        hashed_password="x",
        is_admin=False,
        created_at=datetime.utcnow(),
    )
    group = Group(name="engineers", created_at=datetime.utcnow())
    db_session.add_all([source, user, group])
    db_session.commit()
    db_session.refresh(source)
    db_session.refresh(user)
    db_session.refresh(group)

    membership = UserGroup(user_id=user.id, group_id=group.id)
    grant = SourceGrant(source_id=source.id, group_id=group.id)
    db_session.add_all([membership, grant])
    db_session.commit()

    pfq = make_pfq(user, db_session)
    assert source.id in pfq.allowed_source_ids


def test_empty_grants(db_session):
    """User with no grants and no group memberships gets an empty list (USER-01)."""
    user = User(
        username="charlie",
        hashed_password="x",
        is_admin=False,
        created_at=datetime.utcnow(),
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    pfq = make_pfq(user, db_session)
    assert pfq.allowed_source_ids == []


def test_public_source_visible_to_all(db_session):
    """Sources with is_public=True appear for any authenticated user without explicit grants (USER-01)."""
    source = Source(path="/data/public", is_public=True, created_at=datetime.utcnow())
    user = User(
        username="dana",
        hashed_password="x",
        is_admin=False,
        created_at=datetime.utcnow(),
    )
    db_session.add_all([source, user])
    db_session.commit()
    db_session.refresh(source)
    db_session.refresh(user)

    pfq = make_pfq(user, db_session)
    assert source.id in pfq.allowed_source_ids


def test_no_duplicate_ids(db_session):
    """User with both a direct grant AND a group grant for the same source gets the ID only once."""
    source = Source(path="/data/shared", created_at=datetime.utcnow())
    user = User(
        username="eve",
        hashed_password="x",
        is_admin=False,
        created_at=datetime.utcnow(),
    )
    group = Group(name="ops", created_at=datetime.utcnow())
    db_session.add_all([source, user, group])
    db_session.commit()
    db_session.refresh(source)
    db_session.refresh(user)
    db_session.refresh(group)

    membership = UserGroup(user_id=user.id, group_id=group.id)
    direct_grant = SourceGrant(source_id=source.id, user_id=user.id)
    group_grant = SourceGrant(source_id=source.id, group_id=group.id)
    db_session.add_all([membership, direct_grant, group_grant])
    db_session.commit()

    pfq = make_pfq(user, db_session)
    assert pfq.allowed_source_ids.count(source.id) == 1


def test_admin_sees_all_sources(db_session):
    """Admin user (is_admin=True) sees ALL source IDs regardless of grants (admin bypass)."""
    s1 = Source(path="/data/s1", created_at=datetime.utcnow())
    s2 = Source(path="/data/s2", created_at=datetime.utcnow())
    s3 = Source(path="/data/s3", created_at=datetime.utcnow())
    admin = User(
        username="admin",
        hashed_password="x",
        is_admin=True,
        created_at=datetime.utcnow(),
    )
    db_session.add_all([s1, s2, s3, admin])
    db_session.commit()
    db_session.refresh(s1)
    db_session.refresh(s2)
    db_session.refresh(s3)
    db_session.refresh(admin)

    pfq = make_pfq(admin, db_session)
    assert set(pfq.allowed_source_ids) == {s1.id, s2.id, s3.id}
