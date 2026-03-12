"""Tests for IndexerService — INDX-01, INDX-02, INDX-05."""
import pytest


@pytest.mark.skip(reason="Wave 0 stub — implement in 12-03-PLAN.md")
def test_full_pipeline(db_session, sample_source, file_tree, mock_embedder, mock_vector_db):
    """INDX-01: Full pipeline runs end-to-end on a text file — extract, chunk, embed, upsert."""
    pass


@pytest.mark.skip(reason="Wave 0 stub — implement in 12-03-PLAN.md")
def test_no_raw_content_in_db(db_session, sample_source, file_tree, mock_embedder, mock_vector_db):
    """INDX-02: No raw text is stored in SQLite Chunk or File rows after indexing."""
    pass


@pytest.mark.skip(reason="Wave 0 stub — implement in 12-03-PLAN.md")
def test_incremental_skip(db_session, sample_file, mock_embedder, mock_vector_db):
    """INDX-05: Unchanged file (mtime same) is skipped — zero embeds generated."""
    pass


@pytest.mark.skip(reason="Wave 0 stub — implement in 12-03-PLAN.md")
def test_clock_drift(db_session, sample_file, mock_embedder, mock_vector_db):
    """INDX-05: mtime changed but hash same (clock drift) — mtime updated, no re-embed."""
    pass
