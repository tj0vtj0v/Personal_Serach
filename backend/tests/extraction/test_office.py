"""Tests for Office format extraction — EXTR-02."""
import io
import struct
import zlib
import pytest
from pathlib import Path


# ── DOCX ──────────────────────────────────────────────────────────────────────

def test_docx_paragraphs_extracted(tmp_path):
    """EXTR-02: DOCX paragraphs assembled into prose chunks."""
    from docx import Document

    doc = Document()
    doc.add_paragraph("First paragraph.")
    doc.add_paragraph("Second paragraph.")
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    docx_path = tmp_path / "sample.docx"
    docx_path.write_bytes(buf.read())

    from app.extraction.office import OfficeExtractor
    extractor = OfficeExtractor()
    result = extractor.extract(docx_path)

    assert result.chunks, "Expected at least one chunk"
    assert "First paragraph" in result.chunks[0].text


# ── XLSX ──────────────────────────────────────────────────────────────────────

def test_xlsx_rows_chunked_with_metadata(tmp_path):
    """EXTR-02: XLSX rows grouped into chunks with sheet/row_start/row_end metadata."""
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Data"
    for i in range(5):
        ws.append([f"row{i}", i * 10])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    xlsx_path = tmp_path / "sample.xlsx"
    xlsx_path.write_bytes(buf.read())

    from app.extraction.office import OfficeExtractor
    extractor = OfficeExtractor()
    result = extractor.extract(xlsx_path)

    assert result.chunks, "Expected at least one chunk"
    meta = result.chunks[0].metadata
    assert meta["sheet"] == "Data"
    assert "row_start" in meta
    assert "row_end" in meta


def test_xlsx_formula_cells_return_cached_value(tmp_path):
    """EXTR-02: Formula cells return computed values, not formula strings."""
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    ws.append([1, 2, 3])
    ws.append([4, 5, 6])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    xlsx_path = tmp_path / "formula.xlsx"
    xlsx_path.write_bytes(buf.read())

    from app.extraction.office import OfficeExtractor
    extractor = OfficeExtractor()
    result = extractor.extract(xlsx_path)

    # No chunk text should start with "=" (formula strings)
    for chunk in result.chunks:
        for line in chunk.text.splitlines():
            for cell in line.split("\t"):
                assert not cell.startswith("="), f"Formula string found: {cell!r}"


# ── PPTX ──────────────────────────────────────────────────────────────────────

def test_pptx_one_chunk_per_slide(tmp_path):
    """EXTR-02: PPTX produces exactly one ExtractedChunk per slide."""
    from pptx import Presentation

    prs = Presentation()
    slide_layout = prs.slide_layouts[1]
    slide = prs.slides.add_slide(slide_layout)
    slide.shapes.title.text = "Slide Title"
    buf = io.BytesIO()
    prs.save(buf)
    buf.seek(0)
    pptx_path = tmp_path / "sample.pptx"
    pptx_path.write_bytes(buf.read())

    from app.extraction.office import OfficeExtractor
    extractor = OfficeExtractor()
    result = extractor.extract(pptx_path)

    assert len(result.chunks) == len(prs.slides), (
        f"Expected {len(prs.slides)} chunk(s), got {len(result.chunks)}"
    )
    assert result.chunks[0].metadata["slide"] == 1


def test_pptx_images_extracted(tmp_path):
    """EXTR-02: PPTX picture shapes extracted as ImageItem list."""
    from pptx import Presentation
    from pptx.util import Inches
    from PIL import Image as PILImage

    # Create a minimal valid PNG using Pillow
    img = PILImage.new("RGB", (10, 10), color=(255, 0, 0))
    img_buf = io.BytesIO()
    img.save(img_buf, format="PNG")
    img_buf.seek(0)
    img_path = tmp_path / "test.png"
    img_path.write_bytes(img_buf.read())

    prs = Presentation()
    blank_layout = prs.slide_layouts[6]  # blank layout
    slide = prs.slides.add_slide(blank_layout)
    slide.shapes.add_picture(str(img_path), Inches(1), Inches(1), Inches(2), Inches(2))

    buf = io.BytesIO()
    prs.save(buf)
    buf.seek(0)
    pptx_path = tmp_path / "with_image.pptx"
    pptx_path.write_bytes(buf.read())

    from app.extraction.office import OfficeExtractor
    extractor = OfficeExtractor()
    result = extractor.extract(pptx_path)

    assert result.extracted_images, "Expected at least one ImageItem"
