"""Tests for PDF extraction — EXTR-01, EXTR-04."""
import pytest
from pathlib import Path


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-02")
def test_pdf_text_extracted_per_page():
    """EXTR-01: PDF text layer extracted; chunks have page metadata."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-02")
def test_pdf_embedded_images_extracted():
    """EXTR-01: Images embedded in PDF pages returned as ImageItem list."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-02")
def test_pdf_ocr_gate_triggered_below_threshold(mock_ocr_service):
    """EXTR-04: quality < 0.4 triggers OCR; ocr_used=True on result."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-02")
def test_pdf_ocr_gate_not_triggered_above_threshold(mock_ocr_service):
    """EXTR-04: quality >= 0.4 does NOT trigger OCR; ocr_used=False."""
    ...
