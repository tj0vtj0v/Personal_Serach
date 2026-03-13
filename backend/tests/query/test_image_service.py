"""Tests for ImageQueryService — QURY-05 (text-to-image) and QURY-06 (image-to-image)."""
import numpy as np
import pytest
from unittest.mock import MagicMock, patch

from app.query.image_service import ImageQueryService, ImageSearchResult


def _make_mock_qdrant(num_points: int = 2):
    """Return a QdrantClient mock whose query_points returns num_points fake ScoredPoints."""
    client = MagicMock()
    points = []
    for i in range(num_points):
        p = MagicMock()
        p.score = 0.9 - i * 0.1
        p.payload = {
            "file_path": f"/data/photo_{i}.jpg",
            "mime_type": "image/jpeg",
            "frame_index": i,
            "frame_time_sec": float(i) if i > 0 else None,
            "source_id": 1 if i == 0 else 2,
        }
        points.append(p)
    result = MagicMock()
    result.points = points
    client.query_points.return_value = result
    return client


def test_search_by_text():
    """search_by_text() encodes text with CLIP text model, queries image_clips collection."""
    fake_vec = np.array([[0.1] * 512])

    mock_text_model = MagicMock()
    mock_text_model.embed.return_value = [fake_vec[0]]

    mock_image_model = MagicMock()

    client = _make_mock_qdrant(num_points=2)

    with (
        patch("app.query.image_service.TextEmbedding", return_value=mock_text_model),
        patch("app.query.image_service.ImageEmbedding", return_value=mock_image_model),
    ):
        svc = ImageQueryService(qdrant_client=client)
        results = svc.search_by_text("sunset", allowed_source_ids=[1, 2])

    # Should return 2 ImageSearchResult objects
    assert len(results) == 2
    assert all(isinstance(r, ImageSearchResult) for r in results)

    # First result matches first fake point
    assert results[0].file_path == "/data/photo_0.jpg"
    assert results[0].score == pytest.approx(0.9)
    assert results[1].file_path == "/data/photo_1.jpg"

    # query_points must be called with correct collection and vector name
    call_kwargs = client.query_points.call_args
    assert call_kwargs.kwargs["collection_name"] == "image_clips"
    assert call_kwargs.kwargs["using"] == "clip"

    # Payload filter must include source_id MatchAny([1, 2])
    qfilter = call_kwargs.kwargs["query_filter"]
    assert qfilter is not None
    must_conditions = qfilter.must
    assert len(must_conditions) == 1
    cond = must_conditions[0]
    assert cond.key == "source_id"
    assert set(cond.match.any) == {1, 2}


def test_search_by_image():
    """search_by_image() encodes image file with CLIP image model, queries image_clips."""
    fake_vec = np.array([[0.2] * 512])

    mock_text_model = MagicMock()
    mock_image_model = MagicMock()
    mock_image_model.embed.return_value = [fake_vec[0]]

    client = _make_mock_qdrant(num_points=1)

    with (
        patch("app.query.image_service.TextEmbedding", return_value=mock_text_model),
        patch("app.query.image_service.ImageEmbedding", return_value=mock_image_model),
    ):
        svc = ImageQueryService(qdrant_client=client)
        results = svc.search_by_image("/fake/photo.jpg", allowed_source_ids=[1])

    assert len(results) == 1
    assert isinstance(results[0], ImageSearchResult)

    # query_points called with image_clips and clip vector name
    call_kwargs = client.query_points.call_args
    assert call_kwargs.kwargs["collection_name"] == "image_clips"
    assert call_kwargs.kwargs["using"] == "clip"
