"""Shared fixtures for extraction tests."""
import io
import pytest
from pathlib import Path
from unittest.mock import MagicMock


# ── Synthetic file bytes ─────────────────────────────────────────────────────

@pytest.fixture
def sample_txt_path(tmp_path) -> Path:
    """A plain UTF-8 text file."""
    f = tmp_path / "sample.txt"
    f.write_text("Hello world.\nThis is a test file.\n", encoding="utf-8")
    return f


@pytest.fixture
def sample_iso_path(tmp_path) -> Path:
    """A Latin-1 encoded file to test encoding fallback."""
    f = tmp_path / "latin.txt"
    f.write_bytes("Caf\xe9 and r\xe9sum\xe9\n".encode("latin-1"))
    return f


@pytest.fixture
def mock_ocr_service():
    """OCRService mock that returns predictable text."""
    svc = MagicMock()
    svc.ocr_page.return_value = "OCR extracted text from page"
    svc.ocr_image.return_value = "OCR extracted text from image"
    return svc
