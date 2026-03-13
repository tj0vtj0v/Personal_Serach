"""Tests for image search router — QURY-05 (text-to-image) and QURY-06 (image-to-image)."""
import io
import tempfile
import os
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.auth.dependencies import get_current_user
from app.auth.permissions import PermissionFilteredQuery
from app.query.image_service import ImageSearchResult


class _FakeUser:
    id = 1
    username = "testuser"
    is_active = True
    is_admin = False


def _mock_user():
    return _FakeUser()


class _FakePFQ:
    allowed_source_ids = [1, 2]


def _mock_pfq():
    return _FakePFQ()


def _make_fake_image_results(n: int = 2) -> list[ImageSearchResult]:
    return [
        ImageSearchResult(
            file_path=f"/data/photo_{i}.jpg",
            mime_type="image/jpeg",
            frame_index=i,
            frame_time_sec=None,
            score=0.9 - i * 0.1,
            source_id=1,
        )
        for i in range(n)
    ]


def _make_jpeg_bytes() -> bytes:
    """Create a minimal valid JPEG image in memory."""
    img = Image.new("RGB", (8, 8), color=(128, 64, 32))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)
    return buf.read()


@pytest.fixture()
def client():
    """TestClient with auth and PermissionFilteredQuery overridden."""
    app.dependency_overrides[get_current_user] = _mock_user
    app.dependency_overrides[PermissionFilteredQuery] = _mock_pfq
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.clear()


def test_image_search_endpoint(client):
    """POST /api/image-search with text query returns ranked ImageSearchResult list."""
    fake_results = _make_fake_image_results(2)

    with patch("app.query.image_router._image_query_service") as mock_svc:
        mock_svc.search_by_text.return_value = fake_results

        response = client.post(
            "/api/image-search",
            json={"q": "sunset mountains"},
        )

    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) == 2

    # Each item must have file_path and score
    for item in data:
        assert "file_path" in item
        assert "score" in item

    assert data[0]["file_path"] == "/data/photo_0.jpg"
    assert data[0]["score"] == pytest.approx(0.9)


def test_image_similar_endpoint(client):
    """POST /api/image-search/similar with image upload returns similar images.
    Temp file must be cleaned up after the request."""
    fake_results = _make_fake_image_results(1)
    jpeg_bytes = _make_jpeg_bytes()

    # Track temp files created during the request
    created_tmp_files = []
    original_named_temp = tempfile.NamedTemporaryFile

    def _tracking_named_temp(*args, **kwargs):
        f = original_named_temp(*args, **kwargs)
        created_tmp_files.append(f.name)
        return f

    with (
        patch("app.query.image_router._image_query_service") as mock_svc,
        patch("app.query.image_router.tempfile.NamedTemporaryFile", side_effect=_tracking_named_temp),
    ):
        mock_svc.search_by_image.return_value = fake_results

        response = client.post(
            "/api/image-search/similar",
            files={"file": ("photo.jpg", jpeg_bytes, "image/jpeg")},
        )

    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) == 1
    assert data[0]["file_path"] == "/data/photo_0.jpg"

    # Temp file must be cleaned up (deleted) after request
    for tmp_path in created_tmp_files:
        assert not os.path.exists(tmp_path), f"Temp file not cleaned up: {tmp_path}"
