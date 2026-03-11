"""Tests for PDF extraction -- EXTR-01, EXTR-04."""
import io
import pytest
import pymupdf
from pathlib import Path
from PIL import Image as PILImage

from app.extraction.pdf import PDFExtractor


def _create_text_pdf(tmp_path: Path, text: str = "Lorem ipsum dolor sit amet, consectetur. " * 60) -> Path:
    """Create a minimal PDF with a text layer using pymupdf insert_textbox."""
    doc = pymupdf.open()
    page = doc.new_page()
    # Use insert_textbox so text is laid out across the full page (not clipped to one line)
    page.insert_textbox(page.rect, text, fontsize=11)
    pdf_bytes = doc.tobytes()
    doc.close()
    pdf_path = tmp_path / "test.pdf"
    pdf_path.write_bytes(pdf_bytes)
    return pdf_path


def _create_blank_pdf(tmp_path: Path) -> Path:
    """Create a minimal blank PDF page (no text)."""
    doc = pymupdf.open()
    doc.new_page()
    pdf_bytes = doc.tobytes()
    doc.close()
    pdf_path = tmp_path / "blank.pdf"
    pdf_path.write_bytes(pdf_bytes)
    return pdf_path


def test_pdf_text_extracted_per_page(tmp_path):
    """EXTR-01: PDF text layer extracted; chunks have page metadata."""
    pdf_path = _create_text_pdf(tmp_path)
    extractor = PDFExtractor()
    result = extractor.extract(pdf_path)
    assert len(result.chunks) == 1
    assert result.chunks[0].metadata["page"] == 1


def test_pdf_embedded_images_extracted(tmp_path):
    """EXTR-01: Images embedded in PDF pages returned as ImageItem list with source_page."""
    doc = pymupdf.open()
    page = doc.new_page()
    img = PILImage.new("RGB", (10, 10), color=(255, 0, 0))
    img_bytes = io.BytesIO()
    img.save(img_bytes, format="PNG")
    img_bytes.seek(0)
    page.insert_image(page.rect, stream=img_bytes.read())
    pdf_bytes = doc.tobytes()
    doc.close()
    pdf_path = tmp_path / "with_image.pdf"
    pdf_path.write_bytes(pdf_bytes)

    extractor = PDFExtractor()
    result = extractor.extract(pdf_path)
    assert len(result.extracted_images) > 0
    assert result.extracted_images[0].source_page == 1


def test_pdf_ocr_gate_triggered_below_threshold(tmp_path, mock_ocr_service):
    """EXTR-04: quality < 0.4 triggers OCR; ocr_used=True on result."""
    pdf_path = _create_blank_pdf(tmp_path)
    extractor = PDFExtractor()
    result = extractor.extract(pdf_path, ocr_service=mock_ocr_service)
    assert result.ocr_used is True
    assert mock_ocr_service.ocr_page.called


def test_pdf_ocr_gate_not_triggered_above_threshold(tmp_path, mock_ocr_service):
    """EXTR-04: quality >= 0.4 does NOT trigger OCR; ocr_used=False."""
    # Dense text PDF -- quality score well above 0.4
    pdf_path = _create_text_pdf(tmp_path)
    extractor = PDFExtractor()
    result = extractor.extract(pdf_path, ocr_service=mock_ocr_service)
    assert result.ocr_used is False
    assert not mock_ocr_service.ocr_page.called
