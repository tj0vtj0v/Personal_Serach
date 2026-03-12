"""QueryService behavioral tests — QURY-01, QURY-02."""
import pytest
from unittest.mock import MagicMock, patch
from pathlib import Path


def test_hybrid_search_returns_ranked_results(mock_qdrant_client, mock_cross_encoder, allowed_source_ids):
    """QueryService.search() returns list of SearchHit sorted by rerank_score desc.
    Each hit has: file_path, chunk_index, source_id, mime_type, snippet, rerank_score.
    Source filter restricts to allowed_source_ids only."""
    from app.query.service import QueryService, SearchHit

    mock_embedder = MagicMock()
    mock_embedder.embed.return_value = [[0.1, 0.2, 0.3, 0.4]]
    mock_sparse = MagicMock()
    sparse_result = MagicMock()
    sparse_result.indices = MagicMock()
    sparse_result.indices.tolist.return_value = [0, 1]
    sparse_result.values = MagicMock()
    sparse_result.values.tolist.return_value = [0.5, 0.5]
    mock_sparse.embed.return_value = iter([sparse_result])

    with patch("app.query.service._RERANKER", mock_cross_encoder), \
         patch("app.query.service.SparseTextEmbedding", return_value=mock_sparse), \
         patch("app.query.service.ExtractorDispatcher") as mock_dispatcher_cls:
        mock_dispatcher = MagicMock()
        mock_result = MagicMock()
        mock_chunk = MagicMock()
        mock_chunk.text = "test snippet text"
        mock_result.chunks = [mock_chunk]
        mock_dispatcher.extract.return_value = mock_result
        mock_dispatcher_cls.return_value = mock_dispatcher

        svc = QueryService(qdrant_client=mock_qdrant_client, embedder=mock_embedder)
        hits = svc.search("test query", allowed_source_ids)

    assert isinstance(hits, list)
    assert len(hits) == 1
    hit = hits[0]
    assert isinstance(hit, SearchHit)
    assert hit.file_path == "/data/test.txt"
    assert hit.chunk_index == 0
    assert hit.source_id == 1
    assert hit.mime_type == "text/plain"
    assert hit.rerank_score == 0.9
    assert hit.source == "local"


def test_hybrid_search_applies_source_filter(mock_qdrant_client, mock_cross_encoder, allowed_source_ids):
    """query_points is called with MatchAny(any=allowed_source_ids) in EACH Prefetch.
    Results from disallowed sources never appear in output."""
    from app.query.service import QueryService
    from qdrant_client.models import Prefetch

    mock_embedder = MagicMock()
    mock_embedder.embed.return_value = [[0.1, 0.2, 0.3, 0.4]]
    mock_sparse = MagicMock()
    sparse_result = MagicMock()
    sparse_result.indices = MagicMock()
    sparse_result.indices.tolist.return_value = [0, 1]
    sparse_result.values = MagicMock()
    sparse_result.values.tolist.return_value = [0.5, 0.5]
    mock_sparse.embed.return_value = iter([sparse_result])

    with patch("app.query.service._RERANKER", mock_cross_encoder), \
         patch("app.query.service.SparseTextEmbedding", return_value=mock_sparse), \
         patch("app.query.service.ExtractorDispatcher") as mock_dispatcher_cls:
        mock_dispatcher = MagicMock()
        mock_result = MagicMock()
        mock_chunk = MagicMock()
        mock_chunk.text = "snippet"
        mock_result.chunks = [mock_chunk]
        mock_dispatcher.extract.return_value = mock_result
        mock_dispatcher_cls.return_value = mock_dispatcher

        svc = QueryService(qdrant_client=mock_qdrant_client, embedder=mock_embedder)
        svc.search("test query", allowed_source_ids)

    # Verify query_points was called
    mock_qdrant_client.query_points.assert_called_once()
    call_kwargs = mock_qdrant_client.query_points.call_args

    # Extract prefetch list from either positional or keyword args
    prefetch_list = call_kwargs.kwargs.get("prefetch") or call_kwargs.args[1]
    assert len(prefetch_list) == 2

    # Each Prefetch must have a filter with the source_id constraint
    for prefetch in prefetch_list:
        assert prefetch.filter is not None
        must_conditions = prefetch.filter.must
        assert len(must_conditions) == 1
        cond = must_conditions[0]
        assert cond.key == "source_id"
        assert cond.match.any == allowed_source_ids


def test_reranking_uses_cross_encoder(mock_qdrant_client, mock_cross_encoder, allowed_source_ids):
    """CrossEncoder.rank() is called with (query, [snippet, ...]).
    Results are sorted by rank score descending."""
    from app.query.service import QueryService

    mock_embedder = MagicMock()
    mock_embedder.embed.return_value = [[0.1, 0.2, 0.3, 0.4]]
    mock_sparse = MagicMock()
    sparse_result = MagicMock()
    sparse_result.indices = MagicMock()
    sparse_result.indices.tolist.return_value = [0, 1]
    sparse_result.values = MagicMock()
    sparse_result.values.tolist.return_value = [0.5, 0.5]
    mock_sparse.embed.return_value = iter([sparse_result])

    with patch("app.query.service._RERANKER", mock_cross_encoder), \
         patch("app.query.service.SparseTextEmbedding", return_value=mock_sparse), \
         patch("app.query.service.ExtractorDispatcher") as mock_dispatcher_cls:
        mock_dispatcher = MagicMock()
        mock_result = MagicMock()
        mock_chunk = MagicMock()
        mock_chunk.text = "test snippet"
        mock_result.chunks = [mock_chunk]
        mock_dispatcher.extract.return_value = mock_result
        mock_dispatcher_cls.return_value = mock_dispatcher

        svc = QueryService(qdrant_client=mock_qdrant_client, embedder=mock_embedder)
        hits = svc.search("test query", allowed_source_ids)

    # CrossEncoder.rank should have been called with (query, snippets)
    mock_cross_encoder.rank.assert_called_once()
    rank_args = mock_cross_encoder.rank.call_args.args
    assert rank_args[0] == "test query"
    assert isinstance(rank_args[1], list)

    # Results sorted by rerank_score descending
    assert len(hits) >= 1
    scores = [h.rerank_score for h in hits]
    assert scores == sorted(scores, reverse=True)


def test_relevance_gate_returns_true_above_threshold():
    """is_relevant() returns True when top rerank_score > 0.3."""
    from app.query.service import QueryService, SearchHit, RELEVANCE_THRESHOLD

    hit = SearchHit(
        file_path="/test.txt",
        chunk_index=0,
        source_id=1,
        mime_type="text/plain",
        snippet="test",
        rerank_score=RELEVANCE_THRESHOLD + 0.1,
    )
    assert QueryService.is_relevant([hit]) is True


def test_relevance_gate_returns_false_below_threshold():
    """is_relevant() returns False when top rerank_score <= 0.3 or results empty."""
    from app.query.service import QueryService, SearchHit, RELEVANCE_THRESHOLD

    # Empty list
    assert QueryService.is_relevant([]) is False

    # At threshold (not above)
    hit_at = SearchHit(
        file_path="/test.txt",
        chunk_index=0,
        source_id=1,
        mime_type="text/plain",
        snippet="test",
        rerank_score=RELEVANCE_THRESHOLD,
    )
    assert QueryService.is_relevant([hit_at]) is False

    # Below threshold
    hit_below = SearchHit(
        file_path="/test.txt",
        chunk_index=0,
        source_id=1,
        mime_type="text/plain",
        snippet="test",
        rerank_score=RELEVANCE_THRESHOLD - 0.1,
    )
    assert QueryService.is_relevant([hit_below]) is False


def test_web_fallback_search_returns_results():
    """QueryService.web_fallback_search(query) returns list of SearchHit with source='web'.
    No LLM answer generated. Uses DuckDuckGo instant-answer JSON endpoint."""
    import httpx
    from app.query.service import QueryService, SearchHit

    mock_embedder = MagicMock()
    mock_qdrant = MagicMock()
    mock_sparse = MagicMock()

    fake_ddg_response = {
        "RelatedTopics": [
            {"Text": "Python programming language", "FirstURL": "https://example.com/python"},
            {"Text": "Python snake species", "FirstURL": "https://example.com/snake"},
        ]
    }

    with patch("app.query.service.SparseTextEmbedding", return_value=mock_sparse), \
         patch("app.query.service.httpx.get") as mock_get:
        mock_response = MagicMock()
        mock_response.json.return_value = fake_ddg_response
        mock_get.return_value = mock_response

        svc = QueryService(qdrant_client=mock_qdrant, embedder=mock_embedder)
        hits = svc.web_fallback_search("python")

    assert isinstance(hits, list)
    assert len(hits) > 0
    for hit in hits:
        assert isinstance(hit, SearchHit)
        assert hit.source == "web"
