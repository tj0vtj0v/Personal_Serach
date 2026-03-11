"""Tests for plain text / Markdown / code extraction — EXTR-03."""
import pytest
from pathlib import Path

from app.extraction.plaintext import PlaintextExtractor


def test_txt_utf8_read(sample_txt_path):
    """EXTR-03: UTF-8 .txt file read without error; text non-empty."""
    result = PlaintextExtractor().extract(sample_txt_path)
    assert result.chunks, "chunks should be non-empty"
    assert "Hello world" in result.chunks[0].text


def test_txt_encoding_fallback(sample_iso_path):
    """EXTR-03: Non-UTF-8 file detected by chardet; text decoded without UnicodeDecodeError."""
    result = PlaintextExtractor().extract(sample_iso_path)
    assert result.chunks, "chunks should be non-empty"
    assert "Caf" in result.chunks[0].text


def test_markdown_file_read(tmp_path):
    """EXTR-03: .md file read and returned as single chunk."""
    md_path = tmp_path / "readme.md"
    md_path.write_text("# Title\n\nSome content.", encoding="utf-8")
    result = PlaintextExtractor().extract(md_path)
    assert "markdown" in result.mime_type or "text" in result.mime_type
    assert "Title" in result.chunks[0].text
