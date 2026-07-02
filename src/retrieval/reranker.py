from __future__ import annotations

from typing import Any


class CrossEncoderReranker:
    """Rerank retrieved chunks by scoring each query/chunk pair with a cross-encoder."""

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self._model = None

    @property
    def model(self):
        if self._model is None:
            from sentence_transformers import CrossEncoder

            self._model = CrossEncoder(self.model_name, trust_remote_code=True)
        return self._model

    def load(self) -> None:
        """Load the reranker model before the first query."""
        _ = self.model

    def rerank(
        self,
        query: str,
        scored_chunks: list[tuple[dict[str, Any], float]],
    ) -> list[tuple[dict[str, Any], float]]:
        if not scored_chunks:
            return []

        pairs = [(query, chunk["content"]) for chunk, _score in scored_chunks]
        rerank_scores = self.model.predict(pairs)

        reranked = []
        for (chunk, retrieval_score), rerank_score in zip(scored_chunks, rerank_scores):
            chunk = {**chunk, "rerank_score": float(rerank_score)}
            reranked.append((chunk, retrieval_score))

        return sorted(
            reranked,
            key=lambda item: item[0]["rerank_score"],
            reverse=True,
        )
