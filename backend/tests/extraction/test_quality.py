"""Tests for PDF text quality heuristic -- EXTR-01 (quality scoring)."""
from unittest.mock import MagicMock

from app.extraction.quality import pdf_text_quality


def _make_mock_page(width: float = 595.0, height: float = 842.0):
    """Create a mock PyMuPDF page with a realistic A4 rect."""
    page = MagicMock()
    rect = MagicMock()
    rect.width = width
    rect.height = height
    page.rect = rect
    return page


def test_quality_blank_page_returns_zero():
    """Empty text string -> quality score 0.0."""
    page = _make_mock_page()
    score = pdf_text_quality(page, "")
    assert score == 0.0


def test_quality_dense_page_returns_near_one():
    """Dense A4 text page -> quality score close to 1.0."""
    page = _make_mock_page(width=595.0, height=842.0)
    score = pdf_text_quality(page, "a" * 2500)
    assert score > 0.8


def test_quality_sparse_page_below_threshold():
    """Sparse page (few chars) -> score < 0.4."""
    page = _make_mock_page(width=595.0, height=842.0)
    score = pdf_text_quality(page, "a" * 50)
    assert score < 0.4
