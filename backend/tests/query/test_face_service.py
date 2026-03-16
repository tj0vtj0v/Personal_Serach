"""Tests for FaceQueryService — FACE-03, QURY-07, QURY-08."""
from unittest.mock import MagicMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.models import Base, FaceDetection, File, Person, Source
from app.query.face_service import FaceQueryService, FaceSearchResult


@pytest.fixture()
def db_session():
    """In-memory SQLite with StaticPool — required for shared in-memory DB."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    session = factory()
    yield session
    session.close()


@pytest.fixture()
def mock_qdrant():
    """Mock QdrantClient that returns 2 face embedding hits."""
    client = MagicMock()
    p1 = MagicMock()
    p1.score = 0.92
    p1.payload = {"file_path": "/photos/a.jpg", "bbox": "[10,20,50,60]", "source_id": 1}
    p2 = MagicMock()
    p2.score = 0.88
    p2.payload = {"file_path": "/photos/b.jpg", "bbox": "[5,10,40,50]", "source_id": 1}
    result = MagicMock()
    result.points = [p1, p2]
    client.query_points.return_value = result
    return client


def _seed_alice(session):
    """Seed a Person named Alice with 2 FaceDetections linked to a File."""
    source = Source(path="/photos", source_type="local", is_public=True)
    session.add(source)
    session.flush()

    f = File(
        path="/photos/a.jpg",
        content_hash="abc123",
        mtime=1000.0,
        size=1024,
        mime_type="image/jpeg",
        source_id=source.id,
    )
    session.add(f)
    session.flush()

    person = Person(name="Alice")
    session.add(person)
    session.flush()

    d1 = FaceDetection(
        file_id=f.id,
        vector_id="vec-001",
        person_id=person.id,
        bbox="[10,20,50,60]",
        det_score=0.95,
        confirmed=0,
    )
    d2 = FaceDetection(
        file_id=f.id,
        vector_id="vec-002",
        person_id=person.id,
        bbox="[70,80,110,120]",
        det_score=0.87,
        confirmed=0,
    )
    session.add_all([d1, d2])
    session.commit()
    return person, f


def test_search_by_name(db_session):
    """FACE-03/QURY-07: search_by_name('Alice') returns FaceSearchResult list with matching file paths."""
    _seed_alice(db_session)
    svc = FaceQueryService(qdrant_client=MagicMock())

    results = svc.search_by_name("Alice", db_session)

    assert isinstance(results, list)
    assert len(results) == 2
    for r in results:
        assert isinstance(r, FaceSearchResult)
        assert r.person_name == "Alice"
        assert r.file_path == "/photos/a.jpg"
        assert r.score == 1.0


def test_search_by_name_case_insensitive(db_session):
    """QURY-07: search_by_name('alice') matches persons named 'Alice' (ilike query)."""
    _seed_alice(db_session)
    svc = FaceQueryService(qdrant_client=MagicMock())

    results_lower = svc.search_by_name("alice", db_session)
    results_upper = svc.search_by_name("ALICE", db_session)

    assert len(results_lower) == 2
    assert len(results_upper) == 2
    assert results_lower[0].person_name == "Alice"


def test_search_by_embedding(mock_qdrant):
    """QURY-08: search_by_embedding(emb, allowed_source_ids, limit) queries Qdrant face_embeddings and returns results."""
    svc = FaceQueryService(qdrant_client=mock_qdrant)
    emb = [0.1] * 512

    results = svc.search_by_embedding(emb, allowed_source_ids=[1], limit=10)

    assert isinstance(results, list)
    assert len(results) == 2
    for r in results:
        assert isinstance(r, FaceSearchResult)
        assert r.file_path != ""
        assert r.score > 0

    # Verify Qdrant was called with right collection and filter applied
    mock_qdrant.query_points.assert_called_once()
    call_kwargs = mock_qdrant.query_points.call_args.kwargs
    assert call_kwargs["collection_name"] == "face_embeddings"
    assert call_kwargs["query"] == emb
    assert call_kwargs["limit"] == 10
    # Filter must be present when allowed_source_ids is non-empty
    assert call_kwargs["query_filter"] is not None
