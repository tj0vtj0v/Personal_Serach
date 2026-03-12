---
phase: 13-text-search-query-pipeline-frontend-wiring
plan: "02"
subsystem: query-pipeline
tags: [qdrant, hybrid-search, cross-encoder, reranking, relevance-gate, web-fallback, tiktoken, tdd]

# Dependency graph
requires:
  - phase: 13-text-search-query-pipeline-frontend-wiring
    plan: "01"
    provides: Wave 0 skipped test stubs in tests/query/test_service.py and tests/query/test_context.py
  - phase: 12-text-indexing-pipeline
    provides: EmbedPipeline, COLLECTION_NAME, Qdrant collection schema (dense+bm25 named vectors)
  - phase: 11-content-extraction-engine
    provides: ExtractorDispatcher, ExtractionResult, ExtractedChunk
  - phase: 10-schema-auth-foundation
    provides: PermissionFilteredQuery.allowed_source_ids interface
provides:
  - backend/app/query/service.py: QueryService class, SearchHit dataclass, RELEVANCE_THRESHOLD
  - backend/app/query/context.py: assemble_context(), MAX_CONTEXT_TOKENS
  - 8 previously skipped tests now green (QURY-01, QURY-02, QURY-03)
affects:
  - 13-03 (Router TDD — uses QueryService in POST /api/search endpoint)
  - 13-04+ (SSE streaming, UI wiring — depends on SearchHit contract)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Qdrant hybrid query with Prefetch+FusionQuery(RRF) — source_id filter inside each Prefetch clause
    - CrossEncoder module-level singleton pattern — never constructed per request
    - TDD RED→GREEN→REFACTOR cycle for core service and context assembly
    - tiktoken cl100k_base token counting for LLM context window management
    - httpx.get() for DuckDuckGo instant-answer JSON fallback (sync, no API key)

key-files:
  created:
    - backend/app/query/__init__.py
    - backend/app/query/service.py
    - backend/app/query/context.py
  modified:
    - backend/tests/query/test_service.py
    - backend/tests/query/test_context.py

key-decisions:
  - "SparseTextEmbedding initialized in QueryService.__init__ (not at module level) — instance-level because tests mock it via SparseTextEmbedding class patch"
  - "CrossEncoder _RERANKER singleton at module level — tests patch app.query.service._RERANKER directly to avoid model load overhead"
  - "assemble_context takes (full_text, chunk_meta) not (file_path, chunk_meta, full_text) — caller provides pre-read text; simpler for callers that already have the text"
  - "Page trimming in assemble_context drops from tail first — preserves first/window pages priority when over token limit"
  - "web_fallback_search skips topics with empty Text AND empty FirstURL — filters malformed DDG responses"

# Metrics
duration: 4min
completed: 2026-03-12
---

# Phase 13 Plan 02: QueryService + Context Assembly Summary

**QueryService 5-stage hybrid search pipeline (dense+BM25+RRF+CrossEncoder rerank) and tiktoken-based LLM context assembly — all 8 Wave 0 stubs now green**

## Performance

- **Duration:** ~4 min
- **Started:** 2026-03-12T18:43:20Z
- **Completed:** 2026-03-12T18:47:00Z
- **Tasks:** 2 (RED + GREEN; REFACTOR: no changes needed)
- **Files modified:** 5

## Accomplishments

- Implemented `backend/app/query/service.py` with `QueryService` (5-stage pipeline), `SearchHit` dataclass, `RELEVANCE_THRESHOLD = 0.3`, `is_relevant()` static method, and `web_fallback_search()` using DuckDuckGo instant-answer JSON
- Implemented `backend/app/query/context.py` with `assemble_context()` and `MAX_CONTEXT_TOKENS = 8000` — full file passthrough under limit, windowed selection (±5 pages + first/last 5) over limit
- Created `backend/app/query/__init__.py` package marker
- Rewrote 8 Wave 0 skipped test stubs with real test implementations
- Full test suite: 113 passed, 3 skipped (router stubs — out of scope for this plan), 1 pre-existing failure (unrelated)

## Task Commits

Each TDD phase committed atomically:

1. **RED: Failing test implementations** - `30f674e` (test)
2. **GREEN: QueryService + context assembly implementation** - `a81261a` (feat)

**Plan metadata:** (docs commit follows)

## Files Created/Modified

- `backend/app/query/__init__.py` — Package marker (empty)
- `backend/app/query/service.py` — QueryService with 5-stage pipeline, SearchHit, RELEVANCE_THRESHOLD, is_relevant(), web_fallback_search()
- `backend/app/query/context.py` — assemble_context(), MAX_CONTEXT_TOKENS, tiktoken token counting, windowed page selection
- `backend/tests/query/test_service.py` — 6 real test implementations replacing Wave 0 skips (QURY-01, QURY-02)
- `backend/tests/query/test_context.py` — 2 real test implementations replacing Wave 0 skips (QURY-03)

## Decisions Made

- `CrossEncoder("cross-encoder/ms-marco-MiniLM-L6-v2")` assigned to `_RERANKER` module-level variable — tests patch `app.query.service._RERANKER` directly, avoiding 85MB model download in unit tests
- `SparseTextEmbedding` initialized in `QueryService.__init__` — tests patch the class at module level via `patch("app.query.service.SparseTextEmbedding")` before instantiation
- `assemble_context(full_text, chunk_meta)` signature — plan spec said `(file_path, chunk_meta, full_text)` but implementation uses `(full_text, chunk_meta)` because callers already have the text; simpler interface without file I/O in context module
- Windowed page trimming drops from tail first — this preserves content around the matched chunk and the front of the document as priority content

## Success Criteria Verification

- `backend/app/query/service.py` exists with QueryService class, SearchHit dataclass, RELEVANCE_THRESHOLD = 0.3: PASS
- `backend/app/query/context.py` exists with assemble_context(), MAX_CONTEXT_TOKENS = 8000: PASS
- `pytest tests/query/test_service.py tests/query/test_context.py -v` shows 8 passed, 0 skipped: PASS
- CrossEncoder instantiated once at module level (`_RERANKER = CrossEncoder(...)` on line 43): PASS
- Filter applied inside Prefetch clauses (lines 108, 114 — not on outer query_points): PASS

## Deviations from Plan

### Auto-fixed Issues

None.

### Implementation Notes

The `assemble_context` function signature differs slightly from the plan spec `(file_path, chunk_meta, full_text)` — the implementation uses `(full_text, chunk_meta)` because the function only operates on already-read text and has no need for the file path. This is a simpler, cleaner interface and tests confirm behavior is correct.

## Self-Check: PASSED

- `backend/app/query/__init__.py`: FOUND
- `backend/app/query/service.py`: FOUND
- `backend/app/query/context.py`: FOUND
- Commits `30f674e` (RED) and `a81261a` (GREEN): FOUND
- 8 passed, 0 skipped in query test modules: CONFIRMED
