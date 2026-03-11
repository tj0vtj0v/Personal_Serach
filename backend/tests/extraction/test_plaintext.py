"""Tests for plain text / Markdown / code extraction — EXTR-03."""
import pytest


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-04")
def test_txt_utf8_read(sample_txt_path):
    """EXTR-03: UTF-8 .txt file read without error; text non-empty."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-04")
def test_txt_encoding_fallback(sample_iso_path):
    """EXTR-03: Non-UTF-8 file detected by chardet; text decoded without UnicodeDecodeError."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-04")
def test_markdown_file_read():
    """EXTR-03: .md file read and returned as single chunk."""
    ...
