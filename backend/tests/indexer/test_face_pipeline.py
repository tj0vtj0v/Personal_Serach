"""Tests for FacePipeline — EXTR-08 and FACE-04."""
import uuid
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.models import Base, FaceDetection, File, Source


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


def _make_mock_face(det_score: float, embedding: list[float]):
    """Build a minimal InsightFace face object mock."""
    face = MagicMock()
    face.det_score = det_score
    face.normed_embedding = np.array(embedding)
    face.bbox = np.array([10.0, 20.0, 110.0, 120.0])
    return face


def _make_pipeline(mock_app_instance, session, mock_qdrant):
    """Instantiate FacePipeline with insightface patched out."""
    with patch("insightface.app.FaceAnalysis", return_value=mock_app_instance):
        from app.indexer.face_pipeline import FacePipeline
        pipeline = FacePipeline(qdrant_client=mock_qdrant, session=session)
    return pipeline


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_process_image_upserts_points():
    """EXTR-08: FacePipeline.process_image() detects faces and upserts 512-dim vectors to face_embeddings."""
    session = _make_db_session()

    # Seed a File row so FaceDetection FK is satisfied
    source = Source(path="/src", source_type="local", is_public=False)
    session.add(source)
    session.commit()
    file_record = File(path="/img.jpg", content_hash="abc", mtime=1.0, size=100, source_id=source.id)
    session.add(file_record)
    session.commit()

    mock_qdrant = MagicMock()
    mock_qdrant.collection_exists.return_value = True

    face = _make_mock_face(det_score=0.9, embedding=[0.1] * 512)
    mock_app_instance = MagicMock()
    mock_app_instance.get.return_value = [face]

    # Qdrant ANN returns nothing (new person)
    mock_qdrant.query_points.return_value = MagicMock(points=[])

    with patch("insightface.app.FaceAnalysis", return_value=mock_app_instance), \
         patch("cv2.imread", return_value=np.zeros((480, 640, 3), dtype=np.uint8)):
        from app.indexer.face_pipeline import FacePipeline, FACE_COLLECTION
        pipeline = FacePipeline(qdrant_client=mock_qdrant, session=session)
        result = pipeline.process_image(file_id=file_record.id, source_id=source.id, file_path="/img.jpg")

    # Must return exactly one point_id string
    assert len(result) == 1
    assert isinstance(result[0], str)

    # Must call qdrant.upsert exactly once with correct collection
    mock_qdrant.upsert.assert_called_once()
    call_kwargs = mock_qdrant.upsert.call_args
    assert call_kwargs.kwargs["collection_name"] == FACE_COLLECTION

    # The upserted point's vector must be length 512
    upserted_points = call_kwargs.kwargs["points"]
    assert len(upserted_points) == 1
    assert len(upserted_points[0].vector) == 512

    session.close()


def test_low_confidence_filtered():
    """EXTR-08: Faces with det_score < 0.5 are not upserted to Qdrant."""
    session = _make_db_session()

    source = Source(path="/src2", source_type="local", is_public=False)
    session.add(source)
    session.commit()
    file_record = File(path="/img2.jpg", content_hash="def", mtime=1.0, size=100, source_id=source.id)
    session.add(file_record)
    session.commit()

    mock_qdrant = MagicMock()
    mock_qdrant.collection_exists.return_value = True

    face = _make_mock_face(det_score=0.3, embedding=[0.1] * 512)
    mock_app_instance = MagicMock()
    mock_app_instance.get.return_value = [face]

    with patch("insightface.app.FaceAnalysis", return_value=mock_app_instance), \
         patch("cv2.imread", return_value=np.zeros((480, 640, 3), dtype=np.uint8)):
        from app.indexer.face_pipeline import FacePipeline
        pipeline = FacePipeline(qdrant_client=mock_qdrant, session=session)
        result = pipeline.process_image(file_id=file_record.id, source_id=source.id, file_path="/img2.jpg")

    assert result == []
    mock_qdrant.upsert.assert_not_called()

    session.close()


def test_non_image_returns_empty():
    """EXTR-08: process_image() on a path that cv2 cannot read returns empty list gracefully."""
    session = _make_db_session()

    mock_qdrant = MagicMock()
    mock_qdrant.collection_exists.return_value = True
    mock_app_instance = MagicMock()

    with patch("insightface.app.FaceAnalysis", return_value=mock_app_instance), \
         patch("cv2.imread", return_value=None):
        from app.indexer.face_pipeline import FacePipeline
        pipeline = FacePipeline(qdrant_client=mock_qdrant, session=session)
        result = pipeline.process_image(file_id=99, source_id=1, file_path="/not/an/image.txt")

    assert result == []
    mock_qdrant.upsert.assert_not_called()

    session.close()


def test_reindex_preserves_person():
    """FACE-04: Re-indexing same image does not create a new person_id when existing person matches via ANN."""
    session = _make_db_session()

    source = Source(path="/src3", source_type="local", is_public=False)
    session.add(source)
    session.commit()

    # Seed the file
    file_record = File(path="/img3.jpg", content_hash="ghi", mtime=1.0, size=100, source_id=source.id)
    session.add(file_record)
    session.commit()

    # Existing FaceDetection with a known person_id
    existing_det = FaceDetection(
        file_id=file_record.id,
        vector_id="existing-uuid",
        person_id=5,
        bbox="[10, 20, 110, 120]",
        det_score=0.95,
        confirmed=0,
    )
    session.add(existing_det)
    session.commit()

    mock_qdrant = MagicMock()
    mock_qdrant.collection_exists.return_value = True

    # ANN hit: returns existing point with score above threshold
    ann_hit = MagicMock()
    ann_hit.id = "existing-uuid"
    ann_hit.score = 0.8
    mock_qdrant.query_points.return_value = MagicMock(points=[ann_hit])

    face = _make_mock_face(det_score=0.9, embedding=[0.1] * 512)
    mock_app_instance = MagicMock()
    mock_app_instance.get.return_value = [face]

    with patch("insightface.app.FaceAnalysis", return_value=mock_app_instance), \
         patch("cv2.imread", return_value=np.zeros((480, 640, 3), dtype=np.uint8)):
        from app.indexer.face_pipeline import FacePipeline
        pipeline = FacePipeline(qdrant_client=mock_qdrant, session=session)
        result = pipeline.process_image(file_id=file_record.id, source_id=source.id, file_path="/img3.jpg")

    # A new point was returned
    assert len(result) == 1

    # The new FaceDetection must have person_id=5 (re-used from existing detection)
    new_det = session.query(FaceDetection).filter(
        FaceDetection.vector_id == result[0]
    ).first()
    assert new_det is not None
    assert new_det.person_id == 5, f"Expected person_id=5, got {new_det.person_id}"

    session.close()
