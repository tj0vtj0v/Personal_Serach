import pytest


@pytest.mark.skip(reason="Wave 0 stub — implement in 15-05")
def test_search_by_name():
    """FACE-03/QURY-07: search_by_name('Alice') returns FaceSearchResult list with matching file paths."""
    pass


@pytest.mark.skip(reason="Wave 0 stub — implement in 15-05")
def test_search_by_name_case_insensitive():
    """QURY-07: search_by_name('alice') matches persons named 'Alice' (ilike query)."""
    pass


@pytest.mark.skip(reason="Wave 0 stub — implement in 15-05")
def test_search_by_embedding():
    """QURY-08: search_by_embedding(emb, allowed_source_ids, limit) queries Qdrant face_embeddings and returns results."""
    pass
