import pytest
from app.providers.factory import get_vector_db_provider
from app.providers.base import VectorDBProvider
from app.providers.vector_db.qdrant_memory import QdrantMemoryVectorDBProvider


def test_memory_provider_upsert_and_search():
    provider = QdrantMemoryVectorDBProvider()
    provider.ensure_collection("test_col", 4)
    provider.upsert(
        collection="test_col",
        ids=["a"],
        vectors=[[1.0, 0.0, 0.0, 0.0]],
        payloads=[{"file": "test.txt"}],
    )
    results = provider.search("test_col", query_vector=[1.0, 0.0, 0.0, 0.0], limit=5)
    assert len(results) == 1
    assert results[0]["payload"]["file"] == "test.txt"


def test_memory_provider_satisfies_protocol():
    assert isinstance(QdrantMemoryVectorDBProvider(), VectorDBProvider)


def test_vector_db_provider_swap_no_code_change(monkeypatch):
    monkeypatch.setenv("VECTOR_DB_PROVIDER", "memory")
    provider = get_vector_db_provider()
    assert isinstance(provider, VectorDBProvider)
