"""Tests for Office format extraction — EXTR-02."""
import pytest


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-03")
def test_docx_paragraphs_extracted():
    """EXTR-02: DOCX paragraphs assembled into prose chunks."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-03")
def test_xlsx_rows_chunked_with_metadata():
    """EXTR-02: XLSX rows grouped into chunks with sheet/row_start/row_end metadata."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-03")
def test_xlsx_formula_cells_return_cached_value():
    """EXTR-02: Formula cells return computed values, not formula strings."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-03")
def test_pptx_one_chunk_per_slide():
    """EXTR-02: PPTX produces exactly one ExtractedChunk per slide."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-03")
def test_pptx_images_extracted():
    """EXTR-02: PPTX picture shapes extracted as ImageItem list."""
    ...
