"""QueryService — 5-stage hybrid search pipeline.

Stages:
  1. Embed query (dense + BM25 sparse)
  2. Hybrid query_points with Prefetch + FusionQuery(RRF) and source_id filter in each Prefetch
  3. Re-read snippet for each candidate from disk via ExtractorDispatcher
  4. CrossEncoder.rank() reranking — module-level singleton (never per-request)
  5. Sort by rerank_score, return SearchHit list

QURY-02: is_relevant() relevance gate (threshold 0.3)
QURY-02: web_fallback_search() returns SearchHit list with source='web'
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

import httpx
from fastembed import SparseTextEmbedding
from sentence_transformers import CrossEncoder
from qdrant_client.models import (
    Filter,
    FieldCondition,
    MatchAny,
    Prefetch,
    FusionQuery,
    Fusion,
    SparseVector,
)

from app.extraction.dispatcher import ExtractorDispatcher
from app.indexer.embedding import COLLECTION_NAME

if TYPE_CHECKING:
    from qdrant_client import QdrantClient
    from app.providers.base import EmbeddingProvider

logger = logging.getLogger(__name__)

# Module-level CrossEncoder singleton — loaded once, never per request (Pitfall 3)
_RERANKER: CrossEncoder = CrossEncoder("cross-encoder/ms-marco-MiniLM-L6-v2")

RELEVANCE_THRESHOLD: float = 0.3

_DUCKDUCKGO_URL = "https://api.duckduckgo.com/?q={q}&format=json&no_html=1&skip_disambig=1"


@dataclass
class SearchHit:
    """A single ranked search result."""

    file_path: str
    chunk_index: int
    source_id: int
    mime_type: str
    snippet: str
    rerank_score: float
    source: str = field(default="local")


class QueryService:
    """5-stage hybrid search pipeline."""

    def __init__(self, qdrant_client: "QdrantClient", embedder: "EmbeddingProvider") -> None:
        self._client = qdrant_client
        self._embedder = embedder
        # BM25 sparse embedding model — same model used at index time (Qdrant/bm25)
        self._sparse_model = SparseTextEmbedding(model_name="Qdrant/bm25")

    def search(self, query: str, allowed_source_ids: list[int]) -> list[SearchHit]:
        """Execute the 5-stage hybrid search pipeline.

        Args:
            query: Natural language query string.
            allowed_source_ids: Source IDs the user has access to (from PermissionFilteredQuery).

        Returns:
            List of SearchHit sorted by rerank_score descending.
        """
        # Stage 1: Embed query
        dense_vec = self._embedder.embed([query])[0]
        sparse_result = list(self._sparse_model.embed([query]))[0]

        # Stage 2: Hybrid query_points — filter is INSIDE each Prefetch (Pitfall 2)
        payload_filter = None
        if allowed_source_ids:
            payload_filter = Filter(
                must=[
                    FieldCondition(
                        key="source_id",
                        match=MatchAny(any=allowed_source_ids),
                    )
                ]
            )

        qdrant_result = self._client.query_points(
            collection_name=COLLECTION_NAME,
            prefetch=[
                Prefetch(
                    query=SparseVector(
                        indices=sparse_result.indices.tolist(),
                        values=sparse_result.values.tolist(),
                    ),
                    using="bm25",
                    limit=20,
                    filter=payload_filter,
                ),
                Prefetch(
                    query=dense_vec,
                    using="dense",
                    limit=20,
                    filter=payload_filter,
                ),
            ],
            query=FusionQuery(fusion=Fusion.RRF),
            limit=20,
        )

        points = qdrant_result.points
        if not points:
            return []

        # Stage 3: Re-read snippet for each candidate from disk (INDX-02: no text in payload)
        dispatcher = ExtractorDispatcher()
        candidates: list[dict] = []
        for point in points:
            payload = point.payload
            file_path = payload.get("file_path", "")
            chunk_index = payload.get("chunk_index", 0)
            snippet = self._read_snippet(dispatcher, file_path, chunk_index)
            candidates.append(
                {
                    "payload": payload,
                    "snippet": snippet,
                    "rrf_score": point.score,
                }
            )

        # Stage 4: CrossEncoder reranking — uses module-level singleton _RERANKER
        snippets = [c["snippet"] for c in candidates]
        ranks = _RERANKER.rank(query, snippets)
        # ranks[i] = {"score": float, "corpus_id": int}, sorted by score desc

        # Stage 5: Build SearchHit list sorted by rerank_score descending
        hits: list[SearchHit] = []
        for rank in ranks:
            candidate = candidates[rank["corpus_id"]]
            payload = candidate["payload"]
            hits.append(
                SearchHit(
                    file_path=payload.get("file_path", ""),
                    chunk_index=payload.get("chunk_index", 0),
                    source_id=payload.get("source_id", 0),
                    mime_type=payload.get("mime_type", ""),
                    snippet=candidate["snippet"],
                    rerank_score=rank["score"],
                    source="local",
                )
            )

        return hits

    @staticmethod
    def _read_snippet(dispatcher: ExtractorDispatcher, file_path: str, chunk_index: int) -> str:
        """Re-read snippet text from disk for CrossEncoder input.

        Falls back to empty string if file is missing or extraction fails.
        """
        try:
            path = Path(file_path)
            result = dispatcher.extract(path)
            if result.error or not result.chunks:
                return ""
            if chunk_index < len(result.chunks):
                return result.chunks[chunk_index].text
            return ""
        except Exception:
            logger.warning("Failed to re-read snippet for %s[%d]", file_path, chunk_index)
            return ""

    @staticmethod
    def is_relevant(hits: list[SearchHit]) -> bool:
        """Relevance gate: True iff top hit's rerank_score exceeds RELEVANCE_THRESHOLD.

        Returns False for empty list or score at/below threshold (0.3).
        """
        if not hits:
            return False
        return hits[0].rerank_score > RELEVANCE_THRESHOLD

    def web_fallback_search(self, query: str) -> list[SearchHit]:
        """DuckDuckGo instant-answer fallback when local results are not relevant.

        Returns up to 5 SearchHit entries with source='web'. No LLM answer generated.
        """
        url = _DUCKDUCKGO_URL.format(q=query)
        try:
            response = httpx.get(url, timeout=5.0)
            data = response.json()
        except Exception:
            logger.warning("DuckDuckGo fallback failed for query: %r", query)
            return []

        hits: list[SearchHit] = []
        for topic in data.get("RelatedTopics", [])[:5]:
            text = topic.get("Text", "")
            url_str = topic.get("FirstURL", "")
            if not text and not url_str:
                continue
            hits.append(
                SearchHit(
                    file_path=url_str,
                    chunk_index=0,
                    source_id=0,
                    mime_type="text/html",
                    snippet=text,
                    rerank_score=0.0,
                    source="web",
                )
            )

        return hits
