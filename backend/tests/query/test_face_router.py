"""Tests for face_router — FACE-02, FACE-03, QURY-07, QURY-08."""
import io
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth.dependencies import get_current_user
from app.auth.permissions import PermissionFilteredQuery
from app.db.base import get_session
from app.db.models import Base, FaceDetection, File, Person, Source
from app.main import app
from app.query.face_service import FaceSearchResult


# ---------------------------------------------------------------------------
# Test helpers / fakes
# ---------------------------------------------------------------------------

class _FakeUser:
    id = 1
    username = "testuser"
    is_active = True
    is_admin = False


class _FakePFQ:
    allowed_source_ids = [1, 2]


def _mock_user():
    return _FakeUser()


def _mock_pfq():
    return _FakePFQ()


def _make_test_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return engine


def _make_jpeg_bytes() -> bytes:
    img = Image.new("RGB", (8, 8), color=(128, 64, 32))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)
    return buf.read()


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def db_engine():
    return _make_test_engine()


@pytest.fixture()
def db_session(db_engine):
    factory = sessionmaker(bind=db_engine)
    session = factory()
    yield session
    session.close()


@pytest.fixture()
def client(db_session):
    """TestClient with auth, PFQ, and session overridden."""
    def _override_session():
        yield db_session

    app.dependency_overrides[get_current_user] = _mock_user
    app.dependency_overrides[PermissionFilteredQuery] = _mock_pfq
    app.dependency_overrides[get_session] = _override_session
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.clear()


def _seed_persons(session):
    """Seed 2 persons with detections linked to real File rows."""
    source = Source(path="/photos", source_type="local", is_public=True)
    session.add(source)
    session.flush()

    f1 = File(
        path="/photos/a.jpg",
        content_hash="abc",
        mtime=1000.0,
        size=512,
        mime_type="image/jpeg",
        source_id=source.id,
    )
    f2 = File(
        path="/photos/b.jpg",
        content_hash="def",
        mtime=1001.0,
        size=512,
        mime_type="image/jpeg",
        source_id=source.id,
    )
    session.add_all([f1, f2])
    session.flush()

    p1 = Person(name="Alice", cover_vector_id=None)
    p2 = Person(name=None, cover_vector_id=None)
    session.add_all([p1, p2])
    session.flush()

    d1 = FaceDetection(
        file_id=f1.id, vector_id="v-001", person_id=p1.id,
        bbox="[10,20,50,60]", det_score=0.95, confirmed=0,
    )
    d2 = FaceDetection(
        file_id=f2.id, vector_id="v-002", person_id=p2.id,
        bbox="[5,10,40,50]", det_score=0.80, confirmed=1,
    )
    session.add_all([d1, d2])
    session.commit()
    return p1, p2, d1, d2


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_list_persons(client, db_session):
    """FACE-02: GET /api/faces returns list of Person clusters."""
    p1, p2, _, _ = _seed_persons(db_session)

    resp = client.get("/api/faces")

    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 2
    for item in data:
        assert "id" in item
        assert "name" in item
        assert "detection_count" in item
        assert "cover_thumbnail_url" in item


def test_assign_name(client, db_session):
    """FACE-02: PATCH /api/faces/{person_id}/name assigns name to person."""
    p1, _, _, _ = _seed_persons(db_session)

    resp = client.patch(f"/api/faces/{p1.id}/name", json={"name": "Bob"})

    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Bob"
    assert data["id"] == p1.id

    # Verify DB updated
    db_session.expire(p1)
    updated = db_session.get(Person, p1.id)
    assert updated.name == "Bob"


def test_list_detections(client, db_session):
    """FACE-02: GET /api/faces/{person_id}/detections returns detection list."""
    p1, _, d1, _ = _seed_persons(db_session)

    resp = client.get(f"/api/faces/{p1.id}/detections")

    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 1
    item = data[0]
    assert "id" in item
    assert "file_path" in item
    assert "bbox" in item
    assert "det_score" in item
    assert "confirmed" in item
    assert item["file_path"] == "/photos/a.jpg"


def test_confirm_detection(client, db_session):
    """FACE-02: POST /api/faces/detections/{id}/confirm sets confirmed=1."""
    p1, _, d1, _ = _seed_persons(db_session)

    resp = client.post(f"/api/faces/detections/{d1.id}/confirm")

    assert resp.status_code == 200
    data = resp.json()
    assert data["confirmed"] is True

    db_session.expire(d1)
    updated = db_session.get(FaceDetection, d1.id)
    assert updated.confirmed == 1


def test_reject_detection(client, db_session):
    """FACE-02: DELETE /api/faces/detections/{id}/confirm sets confirmed=0."""
    _, _, _, d2 = _seed_persons(db_session)

    resp = client.delete(f"/api/faces/detections/{d2.id}/confirm")

    assert resp.status_code == 200
    data = resp.json()
    assert data["confirmed"] is False

    db_session.expire(d2)
    updated = db_session.get(FaceDetection, d2.id)
    assert updated.confirmed == 0


def test_name_search_endpoint(client):
    """QURY-07: GET /api/faces/search?name=Alice returns FaceSearchResponse list."""
    fake_results = [
        FaceSearchResult(
            file_path="/photos/a.jpg",
            person_name="Alice",
            bbox="[10,20,50,60]",
            det_score=0.95,
            score=1.0,
            thumbnail_url="/api/image/serve?path=/photos/a.jpg",
        )
    ]

    with patch("app.query.face_router._face_service") as mock_svc:
        mock_svc.search_by_name.return_value = fake_results
        resp = client.get("/api/faces/search?name=Alice")

    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 1
    assert data[0]["file_path"] == "/photos/a.jpg"
    assert data[0]["person_name"] == "Alice"


def test_upload_search(client):
    """QURY-08: POST /api/faces/search/upload with image returns FaceSearchResponse list."""
    jpeg_bytes = _make_jpeg_bytes()

    fake_results = [
        FaceSearchResult(
            file_path="/photos/b.jpg",
            person_name=None,
            bbox="[5,10,40,50]",
            det_score=0.0,
            score=0.88,
            thumbnail_url="/api/image/serve?path=/photos/b.jpg",
        )
    ]

    mock_face = MagicMock()
    mock_face.normed_embedding = MagicMock()
    mock_face.normed_embedding.tolist.return_value = [0.1] * 512

    mock_app_instance = MagicMock()
    mock_app_instance.get.return_value = [mock_face]

    with (
        patch("app.query.face_router._face_service") as mock_svc,
        patch("app.query.face_router._get_face_pipeline") as mock_fp,
    ):
        mock_svc.search_by_embedding.return_value = fake_results
        mock_fp.return_value = mock_app_instance

        resp = client.post(
            "/api/faces/search/upload",
            files={"file": ("face.jpg", jpeg_bytes, "image/jpeg")},
        )

    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 1
    assert data[0]["file_path"] == "/photos/b.jpg"


def test_cluster_trigger(client):
    """POST /api/faces/cluster returns 202 and queues ClusteringService.run."""
    with patch("app.query.face_router.ClusteringService") as mock_cls:
        mock_instance = MagicMock()
        mock_cls.return_value = mock_instance

        resp = client.post("/api/faces/cluster")

    assert resp.status_code == 202
    data = resp.json()
    assert data["status"] == "accepted"
