"""Tests for PDF text quality heuristic — EXTR-01 (quality scoring)."""
import pytest


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-02")
def test_quality_blank_page_returns_zero():
    """Empty text string → quality score 0.0."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-02")
def test_quality_dense_page_returns_near_one():
    """Dense A4 text page → quality score close to 1.0."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implemented in plan 11-02")
def test_quality_sparse_page_below_threshold():
    """Sparse page (few chars) → score < 0.4."""
    ...
