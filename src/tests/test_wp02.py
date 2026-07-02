"""
FULL TEST SUITE FOR DATA INGESTION (WP-02)
-----------------------------------------
This test suite validates:
1. Functional correctness (PDF + DOCX ingestion)
2. Architecture (Strategy Pattern usage)
3. Data integrity (DocumentData structure)
4. Text normalization logic
5. Edge cases & error handling

These tests are designed to:
- Ensure robustness of the ingestion pipeline
- Document system behavior for team members
- Support maintainability and refactoring

How to run the tests:
---------------------
1. Run the tests from the project root:
   pytest src/tests/test_wp02.py -v
"""

import sys
from pathlib import Path

import fitz
import pytest
from docx import Document

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ingestion.data_ingestor import DataIngestor
from ingestion.extractors.base_extractor import BaseExtractor
from ingestion.text_normalizer import TextNormalizer

# =========================================================
# FIXTURES
# =========================================================

@pytest.fixture
def ingestor():
    """Provides a fresh DataIngestor instance for each test."""
    return DataIngestor()


@pytest.fixture
def test_files(tmp_path):
    """Creates small PDF and DOCX files for repeatable ingestion tests."""
    pdf_path = tmp_path / "test.pdf"
    pdf_doc = fitz.open()
    for page_text in ("Payroll test page.", "Accounting test page."):
        page = pdf_doc.new_page()
        page.insert_text((72, 72), page_text)
    pdf_doc.save(pdf_path)
    pdf_doc.close()

    docx_path = tmp_path / "test.docx"
    docx_doc = Document()
    docx_doc.add_paragraph("General introduction for the handbook.")
    docx_doc.add_heading("Payroll", level=1)
    docx_doc.add_paragraph("Payroll process content.")
    docx_doc.add_heading("Accounting", level=1)
    docx_doc.add_paragraph("Accounting process content.")
    docx_doc.save(docx_path)

    return {"pdf": pdf_path, "docx": docx_path}


# =========================================================
# ARCHITECTURE TESTS
# =========================================================

def test_base_extractor_is_abstract():
    """
    Ensures BaseExtractor cannot be instantiated.
    This enforces the interface contract.
    """
    with pytest.raises(TypeError):
        BaseExtractor()


def test_strategy_pattern_selection(ingestor, test_files):
    """
    Ensures the correct extractor is chosen based on file type.
    """
    pdf_docs = ingestor.ingest(str(test_files["pdf"]))
    docx_docs = ingestor.ingest(str(test_files["docx"]))

    assert pdf_docs[0].metadata["file_type"] == "pdf"
    assert docx_docs[0].metadata["file_type"] == "docx"


# =========================================================
# FUNCTIONAL TESTS
# =========================================================

def test_pdf_ingestion_basic(ingestor, test_files):
    """Tests basic PDF ingestion functionality."""
    pdf_path = test_files["pdf"]
    assert pdf_path.exists(), "Missing test.pdf"

    documents = ingestor.ingest(str(pdf_path))

    assert isinstance(documents, list)
    assert len(documents) > 0


def test_docx_ingestion_basic(ingestor, test_files):
    """Tests basic DOCX ingestion functionality."""
    docx_path = test_files["docx"]
    assert docx_path.exists(), "Missing test.docx"

    documents = ingestor.ingest(str(docx_path))

    assert isinstance(documents, list)
    assert len(documents) > 0


# =========================================================
# DATA INTEGRITY TESTS
# =========================================================

def test_documentdata_structure(ingestor, test_files):
    """
    Ensures every returned object has correct structure.
    """
    docs = ingestor.ingest(str(test_files["pdf"]))

    for doc in docs:
        assert hasattr(doc, "content")
        assert hasattr(doc, "metadata")
        assert hasattr(doc, "last_modified_at")

        assert isinstance(doc.content, str)
        assert isinstance(doc.metadata, dict)


def test_metadata_fields_pdf(ingestor, test_files):
    """Validates PDF-specific metadata."""
    docs = ingestor.ingest(str(test_files["pdf"]))

    for i, doc in enumerate(docs):
        assert doc.metadata["file_type"] == "pdf"
        assert doc.metadata["page_number"] == i + 1
        assert "total_pages" in doc.metadata


def test_metadata_fields_docx(ingestor, test_files):
    """Validates DOCX-specific metadata."""
    docs = ingestor.ingest(str(test_files["docx"]))

    for doc in docs:
        assert doc.metadata["file_type"] == "docx"
        assert "section_name" in doc.metadata
        assert "section_index" in doc.metadata


# =========================================================
# TEXT NORMALIZATION TESTS
# =========================================================

def test_text_normalizer_basic():
    """Tests whitespace normalization."""
    raw = "This   is   a   test"
    clean = TextNormalizer.normalize(raw)

    assert "  " not in clean


def test_text_normalizer_hyphen_fix():
    """Tests hyphenation fix across line breaks."""
    raw = "Infor-\nmation"
    clean = TextNormalizer.normalize(raw)

    assert "Information" in clean


def test_text_normalizer_unicode():
    """Tests unicode normalization."""
    raw = "ﬁ"  # special ligature
    clean = TextNormalizer.normalize(raw)

    assert clean == "fi"


def test_text_normalizer_empty():
    """Tests empty input handling."""
    assert TextNormalizer.normalize("") == ""


# =========================================================
# EDGE CASE TESTS
# =========================================================

def test_no_empty_documents(ingestor, test_files):
    """Ensures no empty content is returned."""
    docs = ingestor.ingest(str(test_files["pdf"]))

    for doc in docs:
        assert doc.content.strip() != ""


def test_docx_multiple_sections(ingestor, test_files):
    """Ensures DOCX is split into multiple sections."""
    docs = ingestor.ingest(str(test_files["docx"]))

    section_names = [doc.metadata["section_name"] for doc in docs]
    assert len(section_names) > 1


def test_pdf_page_count_consistency(ingestor, test_files):
    """Ensures page numbering is consistent."""
    docs = ingestor.ingest(str(test_files["pdf"]))

    for i, doc in enumerate(docs):
        assert doc.metadata["page_number"] == i + 1


# =========================================================
# ERROR HANDLING TESTS
# =========================================================

def test_file_not_found(ingestor):
    """Tests missing file handling."""
    with pytest.raises(FileNotFoundError):
        ingestor.ingest("non_existing.pdf")


def test_unsupported_file_type(ingestor, tmp_path):
    """Tests unsupported file type handling."""
    fake_file = tmp_path / "file.txt"
    fake_file.write_text("dummy")

    with pytest.raises(ValueError):
        ingestor.ingest(str(fake_file))
