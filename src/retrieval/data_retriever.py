from common.config import RetrievalConfig
from common.embedding_service import EmbeddingService
from database.chunk_store import search_similar_chunks
from pathlib import Path
from retrieval.reranker import CrossEncoderReranker
from typing import Any


class DataRetriever:
    def __init__(
        self,
        embedding_service: EmbeddingService,
        config: RetrievalConfig | None = None,
        reranker: CrossEncoderReranker | None = None,
    ):
        self.embedding_service = embedding_service
        self.config = config or RetrievalConfig()
        self.reranker = reranker
        if self.reranker is None and self.config.enable_reranking:
            self.reranker = CrossEncoderReranker(self.config.reranker_model)

    def get_data(self, query: str, k: int | None = None) -> list[tuple[dict[str, Any], float]]:
        k = self.config.chunks_to_retrieve if k is None else k
        query_embedding = self.embedding_service.embed_text(query)
        if hasattr(query_embedding, "tolist"):
            query_embedding = query_embedding.tolist()
        candidates = search_similar_chunks(query_embedding, limit=k)
        query_lower = query.lower()

        scored_chunks = []
        for chunk, score in candidates:
            file_path = chunk["file_path"]
            file_name = Path(file_path).name
            if file_name.lower() in query_lower:
                score += self.config.filename_boost
            elif file_path.lower() in query_lower:
                score += self.config.filepath_boost

            scored_chunks.append((chunk, score))

        ranked_chunks = sorted(
            [
                (chunk, score)
                for chunk, score in scored_chunks
                if score >= self.config.min_relevance_score
            ],
            key=lambda x: x[1],
            reverse=True,
        )

        if not self.config.enable_reranking:
            return ranked_chunks[:k]

        rerank_candidates = [
            (chunk, score)
            for chunk, score in ranked_chunks
        ][:k]

        if not rerank_candidates:
            return []

        if self.reranker is None:
            return rerank_candidates[:k]

        return self.reranker.rerank(query, rerank_candidates)[:k]
