import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from common.config import RetrievalConfig
from retrieval import data_retriever
from retrieval.data_retriever import DataRetriever


class FakeEmbeddingService:
    def embed_text(self, text: str) -> str:
        return text

    def get_cosine_similarity(self, query_embedding: str, chunk_embedding: float) -> float:
        return chunk_embedding


class FakeReranker:
    def __init__(self) -> None:
        self.seen_chunks = []

    def rerank(self, query, scored_chunks):
        self.seen_chunks = scored_chunks
        return sorted(
            scored_chunks,
            key=lambda item: item[0]["content"],
            reverse=True,
        )


def test_retriever_prefilters_weak_chunks_before_reranking(monkeypatch):
    chunks = [
        _chunk("strong", 0.7),
        _chunk("weak", 0.1),
        _chunk("medium", 0.4),
    ]
    monkeypatch.setattr(data_retriever, "search_similar_chunks", lambda embedding, limit: chunks[:limit])
    reranker = FakeReranker()
    config = RetrievalConfig(
        enable_reranking=True,
        min_relevance_score=0.25,
        chunks_to_retrieve=10,
    )

    results = DataRetriever(FakeEmbeddingService(), config, reranker).get_data("query")

    assert [chunk["content"] for chunk, _score in reranker.seen_chunks] == ["strong", "medium"]
    assert [chunk["content"] for chunk, _score in results] == ["strong", "medium"]


def test_retriever_uses_reranker_order_for_final_results(monkeypatch):
    chunks = [
        _chunk("a", 0.9),
        _chunk("z", 0.8),
    ]
    monkeypatch.setattr(data_retriever, "search_similar_chunks", lambda embedding, limit: chunks[:limit])
    config = RetrievalConfig(
        enable_reranking=True,
        min_relevance_score=0.0,
        chunks_to_retrieve=2,
    )

    results = DataRetriever(FakeEmbeddingService(), config, FakeReranker()).get_data("query")

    assert [chunk["content"] for chunk, _score in results] == ["z", "a"]
    assert [score for _chunk, score in results] == [0.8, 0.9]


def _chunk(content: str, score: float) -> tuple[dict, float]:
    return (
        {
            "file_path": f"/docs/{content}.pdf",
            "content": content,
            "metadata": {},
            "embedding": [score],
        },
        score,
    )
