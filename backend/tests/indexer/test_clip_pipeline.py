"""Tests for CLIPPipeline — EXTR-06, EXTR-07."""
import uuid
import os
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from PIL import Image

from app.extraction.base import ImageItem
from app.indexer.clip_pipeline import CLIPPipeline, IMAGE_COLLECTION


def _make_fake_embed(dim: int = 512):
    """Return a mock ImageEmbedding class whose embed() yields a single vector."""
    mock_model_instance = MagicMock()
    mock_model_instance.embed.return_value = iter([np.array([0.1] * dim)])
    mock_cls = MagicMock(return_value=mock_model_instance)
    return mock_cls, mock_model_instance


@pytest.fixture()
def mock_qdrant():
    client = MagicMock()
    client.collection_exists.return_value = True
    return client


def test_upsert_image(mock_qdrant):
    """upsert_image() embeds an image file and upserts to 'image_clips' collection."""
    mock_cls, mock_model = _make_fake_embed()

    with patch("app.indexer.clip_pipeline.ImageEmbedding", mock_cls):
        pipeline = CLIPPipeline(mock_qdrant)
        # Override embed to always yield a new iterator for each call
        mock_model.embed.side_effect = lambda paths: iter([np.array([0.1] * 512)])

        point_id = pipeline.upsert_image(
            file_id=1,
            source_id=2,
            file_path="/fake/photo.jpg",
            mime_type="image/jpeg",
        )

    # Assert upsert called once with correct collection
    mock_qdrant.upsert.assert_called_once()
    call_kwargs = mock_qdrant.upsert.call_args
    assert call_kwargs.kwargs["collection_name"] == IMAGE_COLLECTION

    # Assert returned ID matches deterministic uuid5 scheme
    expected_id = str(uuid.uuid5(uuid.NAMESPACE_URL, "1:img:0"))
    assert point_id == expected_id


def test_upsert_extracted_image(mock_qdrant, tmp_path):
    """upsert_extracted_image() handles ImageItem bytes via a temp file that is cleaned up."""
    mock_cls, mock_model = _make_fake_embed()

    with patch("app.indexer.clip_pipeline.ImageEmbedding", mock_cls):
        pipeline = CLIPPipeline(mock_qdrant)
        mock_model.embed.side_effect = lambda paths: iter([np.array([0.1] * 512)])

        img_item = ImageItem(data=b"fake_bytes", ext="jpeg", source_page=1, source_shape="Image0")
        point_id = pipeline.upsert_extracted_image(
            file_id=3,
            source_id=2,
            parent_file_path="/doc.pdf",
            img_item=img_item,
        )

    # Assert upsert was called
    mock_qdrant.upsert.assert_called_once()

    # Assert no temp files remain on disk (cleanup happened)
    import tempfile
    tmp_dir = tempfile.gettempdir()
    leftover = [f for f in os.listdir(tmp_dir) if f.endswith(".jpeg") and "tmp" in f.lower()]
    assert leftover == [], f"Temp files left on disk: {leftover}"

    # Assert deterministic point ID
    expected_id = str(uuid.uuid5(uuid.NAMESPACE_URL, "3:ext:1:Image0"))
    assert point_id == expected_id


def test_upsert_video_keyframes(mock_qdrant):
    """upsert_video_keyframes() upserts one point per keyframe and returns (point_ids, kf_paths) tuple."""
    mock_cls, mock_model = _make_fake_embed()

    # Build 3 fake PIL images
    fake_frames = [(Image.new("RGB", (64, 64)), float(i)) for i in range(3)]

    with patch("app.indexer.clip_pipeline.ImageEmbedding", mock_cls), \
         patch("app.indexer.clip_pipeline.VideoKeyframeExtractor") as mock_extractor_cls:

        mock_extractor_instance = MagicMock()
        mock_extractor_instance.extract_keyframes.return_value = fake_frames
        mock_extractor_cls.return_value = mock_extractor_instance

        pipeline = CLIPPipeline(mock_qdrant)
        mock_model.embed.side_effect = lambda paths: iter([np.array([0.1] * 512)])

        point_ids, kf_paths = pipeline.upsert_video_keyframes(
            file_id=5,
            source_id=2,
            file_path="/fake/clip.mp4",
            mime_type="video/mp4",
        )

    # Assert upsert called 3 times (once per keyframe)
    assert mock_qdrant.upsert.call_count == 3

    # Assert 3 deterministic point IDs returned
    assert len(point_ids) == 3
    for i, pid in enumerate(point_ids):
        expected = str(uuid.uuid5(uuid.NAMESPACE_URL, f"5:vid:{i}"))
        assert pid == expected, f"Frame {i}: expected {expected}, got {pid}"

    # Assert 3 keyframe paths returned (caller must unlink them)
    assert len(kf_paths) == 3
    for kf_path in kf_paths:
        assert isinstance(kf_path, str), "Each keyframe path must be a string"
        assert kf_path.endswith(".jpg"), "Keyframe temp files must end in .jpg"


def test_upsert_video_keyframes_empty(mock_qdrant):
    """upsert_video_keyframes() returns ([], []) when no keyframes extracted."""
    mock_cls, _ = _make_fake_embed()

    with patch("app.indexer.clip_pipeline.ImageEmbedding", mock_cls), \
         patch("app.indexer.clip_pipeline.VideoKeyframeExtractor") as mock_extractor_cls:

        mock_extractor_instance = MagicMock()
        mock_extractor_instance.extract_keyframes.return_value = []
        mock_extractor_cls.return_value = mock_extractor_instance

        pipeline = CLIPPipeline(mock_qdrant)
        point_ids, kf_paths = pipeline.upsert_video_keyframes(
            file_id=7,
            source_id=1,
            file_path="/fake/empty.mp4",
            mime_type="video/mp4",
        )

    assert point_ids == []
    assert kf_paths == []
    mock_qdrant.upsert.assert_not_called()
