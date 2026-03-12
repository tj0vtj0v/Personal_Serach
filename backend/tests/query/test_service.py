"""QueryService behavioral stubs — QURY-01, QURY-02."""
import pytest


@pytest.mark.skip(reason="Wave 0 stub — implement in plan 13-02 (QURY-01)")
def test_hybrid_search_returns_ranked_results():
    """QueryService.search() returns list of SearchHit sorted by rerank_score desc.
    Each hit has: file_path, chunk_index, source_id, mime_type, snippet, rerank_score.
    Source filter restricts to allowed_source_ids only."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implement in plan 13-02 (QURY-01)")
def test_hybrid_search_applies_source_filter():
    """query_points is called with MatchAny(any=allowed_source_ids) in EACH Prefetch.
    Results from disallowed sources never appear in output."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implement in plan 13-02 (QURY-01)")
def test_reranking_uses_cross_encoder():
    """CrossEncoder.rank() is called with (query, [snippet, ...]).
    Results are sorted by rank score descending."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implement in plan 13-02 (QURY-02)")
def test_relevance_gate_returns_true_above_threshold():
    """is_relevant() returns True when top rerank_score > 0.3."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implement in plan 13-02 (QURY-02)")
def test_relevance_gate_returns_false_below_threshold():
    """is_relevant() returns False when top rerank_score <= 0.3 or results empty."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implement in plan 13-02 (QURY-02)")
def test_web_fallback_search_returns_results():
    """QueryService.web_fallback_search(query) returns list of SearchHit with source='web'.
    No LLM answer generated. Uses DuckDuckGo instant-answer JSON endpoint."""
    ...
