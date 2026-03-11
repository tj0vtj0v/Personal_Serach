"""Tests for ChunkingService — EXTR-05."""
import pytest


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-06")
def test_prose_chunks_within_token_limit():
    """EXTR-05: Prose chunks do not exceed 512 tokens."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-06")
def test_prose_chunk_overlap():
    """EXTR-05: Consecutive prose chunks share ~50-token overlap."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-06")
def test_code_chunks_use_language_separators():
    """EXTR-05: Python code split at function/class boundaries."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-06")
def test_xlsx_chunk_metadata_has_sheet_and_rows():
    """EXTR-05: XLSX chunk metadata contains sheet name and row_start/row_end."""
    ...
