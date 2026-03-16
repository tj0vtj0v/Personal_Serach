"""Tests for ClusteringService — FACE-01 and FACE-04."""
import uuid
from unittest.mock import MagicMock

import numpy as np
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.models import Base, FaceDetection, File, Person, Source


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_db_session():
    """In-memory SQLite session with StaticPool (required for SQLite in-memory)."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    return factory()


def _normalized_vector(dim: int, hot_index: int) -> list[float]:
    """Return a unit vector (L2-normalized) with 1.0 at hot_index and 0 elsewhere."""
    v = np.zeros(dim, dtype=np.float32)
    v[hot_index] = 1.0
    # Already normalized; add tiny variation to ensure it's exactly unit length
    return v.tolist()


def _make_qdrant_point(vector_id: str, vector: list[float]):
    """Build a minimal mock Qdrant point."""
    point = MagicMock()
    point.id = vector_id
    point.vector = vector
    point.payload = {}
    return point


def _make_session_with_source_and_file(session):
    """Seed a Source and File row so FaceDetection FK constraints pass."""
    source = Source(path="/src", source_type="local", is_public=False)
    session.add(source)
    session.commit()
    file_record = File(path="/img.jpg", content_hash="abc", mtime=1.0, size=100, source_id=source.id)
    session.add(file_record)
    session.commit()
    return source, file_record


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_clustering_assigns_persons():
    """FACE-01: ClusteringService.run() creates Person rows for each HDBSCAN cluster label >= 0."""
    from app.indexer.cluster_service import ClusteringService

    session = _make_db_session()
    source, file_record = _make_session_with_source_and_file(session)

    # Two tight clusters of 3 embeddings each (512 dims, L2-normalized)
    # Group A: near [1,0,...,0]; Group B: near [0,1,...,0]
    DIM = 512
    group_a_vecs = []
    for i in range(3):
        v = np.zeros(DIM, dtype=np.float32)
        v[0] = 1.0
        v[i + 1] = 0.01  # tiny perturbation
        v = v / np.linalg.norm(v)
        group_a_vecs.append(v.tolist())

    group_b_vecs = []
    for i in range(3):
        v = np.zeros(DIM, dtype=np.float32)
        v[1] = 1.0
        v[i + 2] = 0.01  # tiny perturbation (offset to avoid overlap with group A)
        v = v / np.linalg.norm(v)
        group_b_vecs.append(v.tolist())

    all_vecs = group_a_vecs + group_b_vecs
    vector_ids = [f"vec-{i}" for i in range(6)]

    # Create FaceDetection rows for all 6 vectors (person_id=None initially)
    for vid, vec in zip(vector_ids, all_vecs):
        det = FaceDetection(
            file_id=file_record.id,
            vector_id=vid,
            bbox="[0,0,100,100]",
            det_score=0.9,
            confirmed=0,
        )
        session.add(det)
    session.commit()

    # Mock Qdrant scroll to return 6 synthetic points
    mock_qdrant = MagicMock()
    mock_points = [_make_qdrant_point(vid, vec) for vid, vec in zip(vector_ids, all_vecs)]
    mock_qdrant.scroll.return_value = (mock_points, None)

    result = ClusteringService().run(session, mock_qdrant)

    # Must create exactly 2 Person rows
    person_count = session.query(Person).count()
    assert person_count == 2, f"Expected 2 Person rows, got {person_count}"

    # Must return correct cluster/noise counts
    assert result["clusters"] == 2, f"Expected clusters=2, got {result['clusters']}"
    assert result["noise"] == 0, f"Expected noise=0, got {result['noise']}"

    # All 6 FaceDetections must have person_id set
    unassigned = session.query(FaceDetection).filter(FaceDetection.person_id == None).count()
    assert unassigned == 0, f"Expected 0 unassigned detections, got {unassigned}"

    session.close()


def test_noise_no_person():
    """FACE-01: Face embeddings with HDBSCAN label -1 (noise) do not create or update Person rows."""
    from app.indexer.cluster_service import ClusteringService

    session = _make_db_session()
    source, file_record = _make_session_with_source_and_file(session)

    # 5 maximally-spread unit vectors (each along its own axis) — HDBSCAN
    # with min_cluster_size=3 cannot form a cluster from 5 lone points spread far apart.
    DIM = 512
    all_vecs = []
    for i in range(5):
        v = np.zeros(DIM, dtype=np.float32)
        v[i] = 1.0
        all_vecs.append(v.tolist())
    vector_ids = [f"noise-vec-{i}" for i in range(5)]

    for vid in vector_ids:
        det = FaceDetection(
            file_id=file_record.id,
            vector_id=vid,
            bbox="[0,0,100,100]",
            det_score=0.9,
            confirmed=0,
        )
        session.add(det)
    session.commit()

    mock_qdrant = MagicMock()
    mock_points = [_make_qdrant_point(vid, vec) for vid, vec in zip(vector_ids, all_vecs)]
    mock_qdrant.scroll.return_value = (mock_points, None)

    result = ClusteringService().run(session, mock_qdrant)

    # No Person rows should be created
    person_count = session.query(Person).count()
    assert person_count == 0, f"Expected 0 Person rows, got {person_count}"

    assert result["clusters"] == 0, f"Expected clusters=0, got {result['clusters']}"
    assert result["noise"] == 5, f"Expected noise=5, got {result['noise']}"

    # All FaceDetection.person_id must remain None
    assigned = session.query(FaceDetection).filter(FaceDetection.person_id != None).count()
    assert assigned == 0, f"Expected 0 assigned detections, got {assigned}"

    session.close()


def test_named_person_preserved_after_recluster():
    """FACE-04: A Person row with name set retains its name after ClusteringService re-runs.

    Setup: 6 embeddings — 3 near [1,0,...] (Alice's cluster) and 3 near [0,1,...] (unknown cluster).
    HDBSCAN needs two groups with high inter-cluster contrast to find the density structure.
    Alice's name must survive after re-running ClusteringService.
    """
    from app.indexer.cluster_service import ClusteringService

    session = _make_db_session()
    source, file_record = _make_session_with_source_and_file(session)

    # Pre-create a named Person
    alice = Person(name="Alice")
    session.add(alice)
    session.commit()

    DIM = 512
    # Group A: Alice's cluster near [1, 0, ...]
    group_a_vecs = []
    for i in range(3):
        v = np.zeros(DIM, dtype=np.float32)
        v[0] = 1.0
        v[i + 1] = 0.01
        v = v / np.linalg.norm(v)
        group_a_vecs.append(v.tolist())

    # Group B: unknown cluster near [0, 1, ...]
    group_b_vecs = []
    for i in range(3):
        v = np.zeros(DIM, dtype=np.float32)
        v[1] = 1.0
        v[i + 2] = 0.01
        v = v / np.linalg.norm(v)
        group_b_vecs.append(v.tolist())

    all_vecs = group_a_vecs + group_b_vecs
    vector_ids_a = [f"alice-vec-{i}" for i in range(3)]
    vector_ids_b = [f"other-vec-{i}" for i in range(3)]
    all_ids = vector_ids_a + vector_ids_b

    # Alice's first detection already has person_id set
    det_alice = FaceDetection(
        file_id=file_record.id,
        vector_id=vector_ids_a[0],
        person_id=alice.id,
        bbox="[0,0,100,100]",
        det_score=0.9,
        confirmed=0,
    )
    session.add(det_alice)
    # Other vectors (Alice's group + unknown group) not yet assigned
    for vid in vector_ids_a[1:] + vector_ids_b:
        det = FaceDetection(
            file_id=file_record.id,
            vector_id=vid,
            bbox="[0,0,100,100]",
            det_score=0.9,
            confirmed=0,
        )
        session.add(det)
    session.commit()

    mock_qdrant = MagicMock()
    mock_points = [_make_qdrant_point(vid, vec) for vid, vec in zip(all_ids, all_vecs)]
    mock_qdrant.scroll.return_value = (mock_points, None)

    result = ClusteringService().run(session, mock_qdrant)

    # Alice's Person row must still have name="Alice"
    session.refresh(alice)
    assert alice.name == "Alice", f"Expected name='Alice', got {alice.name!r}"

    # Must have created 2 clusters total (Alice's + the unknown cluster)
    assert result["clusters"] == 2, f"Expected clusters=2, got {result['clusters']}"
    assert result["noise"] == 0, f"Expected noise=0, got {result['noise']}"

    session.close()
