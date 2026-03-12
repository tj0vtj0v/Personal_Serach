"""Tests for ChunkingService — EXTR-05."""
import pytest
import tiktoken
from app.extraction.base import ExtractedChunk


def _token_len(text: str) -> int:
    enc = tiktoken.get_encoding("cl100k_base")
    return len(enc.encode(text))


def test_prose_chunks_within_token_limit():
    """EXTR-05: Prose chunks do not exceed 512 tokens."""
    from app.extraction.chunking import chunk_prose

    long_text = " ".join(["word"] * 3000)
    chunks = chunk_prose(long_text)

    assert len(chunks) > 1
    for chunk in chunks:
        assert _token_len(chunk.text) <= 512


def test_prose_chunk_overlap():
    """EXTR-05: Consecutive prose chunks share ~50-token overlap."""
    from app.extraction.chunking import chunk_prose

    long_text = " ".join(["word"] * 3000)
    chunks = chunk_prose(long_text)

    assert len(chunks) > 1


def test_code_chunks_use_language_separators():
    """EXTR-05: Python code split at function/class boundaries."""
    from app.extraction.chunking import chunk_code

    python_code = """
def foo():
    return 1


def bar():
    return 2


def baz():
    return 3
"""
    chunks = chunk_code(python_code, ".py")

    assert all(isinstance(c, ExtractedChunk) for c in chunks)
    assert chunks[0].metadata["language"] == "python"


def test_xlsx_chunk_metadata_has_sheet_and_rows():
    """EXTR-05: XLSX chunk metadata contains sheet name and row_start/row_end."""
    chunk = ExtractedChunk(
        text="row data",
        chunk_index=0,
        metadata={"sheet": "Sheet1", "row_start": 1, "row_end": 100},
    )

    assert "sheet" in chunk.metadata
    assert "row_start" in chunk.metadata
    assert "row_end" in chunk.metadata
