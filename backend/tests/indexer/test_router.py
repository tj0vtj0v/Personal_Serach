"""Tests for indexer FastAPI router — INDX-03, INDX-06."""
import pytest


@pytest.mark.skip(reason="Wave 0 stub — implement in 12-04-PLAN.md")
def test_manual_trigger():
    """INDX-03: POST /api/index/run returns 202 and triggers background indexing."""
    pass


@pytest.mark.skip(reason="Wave 0 stub — implement in 12-04-PLAN.md")
def test_status_endpoint():
    """INDX-06: GET /api/index/status returns per-source last_run, file_counts, errors."""
    pass
