---
phase: 13-text-search-query-pipeline-frontend-wiring
verified: 2026-03-12T23:58:00Z
status: passed
score: 11/11 requirements verified
re_verification: true
  previous_status: gaps_found
  previous_score: 9/11
  gaps_closed:
    - "ResultsList.svelte stub-data import removed — now imports from $lib/types.js and keys each-block on result.file_path"
    - "GET /api/search/facets now queries File.mime_type from DB via select(File.mime_type).where(...).distinct() — hardcoded empty list removed"
  gaps_remaining: []
  regressions: []
human_verification:
  - test: "Navigate to / and submit a search query"
    expected: "Results list renders real API data (filename, snippet, rerank_score). No JavaScript runtime errors. Each ResultCard shows Open and Copy buttons. Re-searching updates the list with no stale cards."
    why_human: "Svelte 5 runtime rendering and keyed-each reconciliation require live browser execution to confirm correct DOM behavior."
  - test: "Navigate to /directories, add a source path, remove it, then trigger an index run"
    expected: "Source appears in list after add, disappears after remove, Index Now button shows Running status then returns to Idle."
    why_human: "Full user flow with real backend (Postgres + Qdrant running) cannot be verified statically."
  - test: "Submit a search query that matches local documents and observe both AI Summary panels"
    expected: "Both panels stream real Ollama tokens character by character with different content (Perspective A vs B). No stub text appears."
    why_human: "SSE streaming and Ollama integration require a live backend with Ollama running."
  - test: "Submit a search query and open the File Type dropdown in the filter panel"
    expected: "Dropdown shows real mime types (e.g. application/pdf, text/plain) from indexed files — not just All Types."
    why_human: "Requires indexed files with mime_type populated; cannot verify populated facets without live backend data."
---

# Phase 13: Text Search Query Pipeline + Frontend Wiring — Verification Report

**Phase Goal:** A user can type a natural language query and receive real hybrid search results with real LLM answers streamed from Ollama — all stub data removed, every UI component wired to live API responses.
**Verified:** 2026-03-12T23:58:00Z
**Status:** human_needed (all automated checks passed; 4 runtime behaviors require live verification)
**Re-verification:** Yes — after gap closure via plan 13-08

---

## Re-verification Summary

| Item | Previous | Now |
|------|----------|-----|
| ResultsList stub-data import | FAILED | VERIFIED |
| GET /api/search/facets mime_types | PARTIAL | VERIFIED |
| All other truths | VERIFIED | VERIFIED (regression-checked) |
| Regressions introduced | — | None |

**Gap closure commit:** `63307cc` — 9 files, atomic commit including all pre-applied fixes and new tests.

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | QueryService implements 5-stage hybrid search (dense + BM25 + RRF + CrossEncoder) | VERIFIED | `backend/app/query/service.py` — full pipeline in QueryService.search() |
| 2 | Relevance gate falls back to DuckDuckGo web results when score <= 0.3 | VERIFIED | `service.py`: is_relevant() checks threshold; web_fallback_search() returns SearchHit(source='web') |
| 3 | LLM context assembles full file text or ±5-page window under 8000 tokens | VERIFIED | `backend/app/query/context.py` — assemble_context() with tiktoken cl100k_base; windowing logic present |
| 4 | POST /api/search, GET /api/search/stream, GET /api/search/facets, POST /api/open-folder exist and registered | VERIFIED | `backend/app/query/router.py` — all 4 endpoints; `main.py` line 79: app.include_router() |
| 5 | SSE stream yields real Ollama tokens with perspective a and b | VERIFIED | router.py: run_in_threadpool for Qdrant, ollama.AsyncClient.generate(stream=True), ServerSentEvent yields |
| 6 | POST /api/open-folder calls subprocess explorer.exe /select, | VERIFIED | router.py line 238: subprocess.run(['explorer.exe', '/select,', str(body.path)], check=False) |
| 7 | All stub/mock data removed from every frontend component | VERIFIED | `ResultsList.svelte` now imports from `$lib/types.js` and keys each-block on `result.file_path`; grep across all frontend/src finds zero stub-data references |
| 8 | Main page calls searchQuery() and passes real SearchResult[] to ResultsList and FilterPanel | VERIFIED | `+page.svelte` — imports searchQuery from $lib/api.js; imports SearchResult from $lib/types.js; no stub-data |
| 9 | AnswerPanel connects to EventSource /api/search/stream and renders token stream | VERIFIED | `AnswerPanel.svelte` — streamAnswer() from $lib/api.js; $effect listener for 'token', 'done', 'fallback' events |
| 10 | FilterPanel loads facet options from GET /api/search/facets on mount | VERIFIED | `FilterPanel.svelte` — getFacets() in onMount; mime_types now populated from DB |
| 11 | GET /api/search/facets returns real mime_types from DB query | VERIFIED | `router.py` lines 215-224: select(File.mime_type).where(File.source_id.in_(allowed), File.mime_type.isnot(None)).distinct() |
| 12 | File model has mime_type column; alembic migration 0003 adds it | VERIFIED | `backend/app/db/models.py` line 22: `mime_type: Mapped[str \| None] = mapped_column(String(255), nullable=True, index=True)`; migration 0003 confirmed |
| 13 | IndexerService._process_file sets mime_type on File rows during indexing | VERIFIED | `backend/app/indexer/service.py` line 87: `mime_type=result.mime_type` in File() constructor |
| 14 | Directory Manager exists at /directories with add/remove/index UI | VERIFIED | `frontend/src/routes/directories/+page.svelte` — getSources, addSource, deleteSource, triggerIndex, getIndexStatus wired |
| 15 | Navigation link to /directories exists in layout | VERIFIED | `+layout.svelte` line 14: `<a href="/directories" ...>Directories</a>` |

**Score:** 15/15 truths verified (11/11 phase requirements covered)

---

## Required Artifacts

| Artifact | Provides | Status | Details |
|----------|----------|--------|---------|
| `backend/app/query/__init__.py` | Query module package marker | VERIFIED | File exists |
| `backend/app/query/service.py` | QueryService, SearchHit, RELEVANCE_THRESHOLD | VERIFIED | Full implementation; _RERANKER singleton; all 3 public methods |
| `backend/app/query/context.py` | assemble_context(), MAX_CONTEXT_TOKENS=8000 | VERIFIED | Full implementation with tiktoken |
| `backend/app/query/router.py` | 4 FastAPI endpoints wired to QueryService | VERIFIED | Full implementation; facets endpoint now queries File.mime_type |
| `backend/app/main.py` | query router registered under /api | VERIFIED | Line 7 imports query router; line 79 includes it |
| `backend/app/db/models.py` | File.mime_type column | VERIFIED | Line 22: nullable String(255) with index |
| `backend/alembic/versions/0003_add_mime_type_to_files.py` | Alembic migration for mime_type | VERIFIED | add_column + create_index in upgrade(); downgrade() cleans up |
| `backend/app/indexer/service.py` | _process_file sets mime_type | VERIFIED | Line 87: mime_type=result.mime_type when creating File record |
| `frontend/src/lib/types.ts` | SearchResult, FacetsResponse, SourceInfo, IndexStatus | VERIFIED | All 4 interfaces present with correct shapes |
| `frontend/src/lib/api.ts` | 9 typed fetch helpers | VERIFIED | All 9 functions exported; addSource, deleteSource present |
| `frontend/src/routes/+page.svelte` | Main page wired to searchQuery() | VERIFIED | No stub-data imports; uses $lib/api and $lib/types |
| `frontend/src/lib/components/AnswerPanel.svelte` | SSE consumer with {query, perspective} props | VERIFIED | EventSource via streamAnswer(); no stub imports |
| `frontend/src/lib/components/DualAnswerLayout.svelte` | Two AnswerPanel instances with real query prop | VERIFIED | No stub imports; passes query + perspective |
| `frontend/src/lib/components/FilterPanel.svelte` | getFacets() on mount; real source/mime dropdowns | VERIFIED | No stub imports; getFacets wired; mime_types now sourced from DB |
| `frontend/src/lib/components/ResultCard.svelte` | Open Folder button calling openFolder() | VERIFIED | openFolder() wired; no stub imports |
| `frontend/src/lib/components/ResultsList.svelte` | Renders SearchResult[] list | VERIFIED | Imports from $lib/types.js (not stub-data.js); each-block keyed on result.file_path |
| `frontend/src/routes/directories/+page.svelte` | Directory Manager with add/remove/index | VERIFIED | Full implementation with all required data-testid attributes |
| `frontend/src/routes/+layout.svelte` | Nav link to /directories | VERIFIED | Link present in nav bar |
| `backend/app/routers/admin.py` | DELETE /api/admin/sources/{source_id} | VERIFIED | Lines 288-299 |
| `frontend/src/tests/ResultsList.test.ts` | Vitest tests for ResultsList | VERIFIED | 3 tests: empty state, multi-result render, file_path key reconciliation |
| `backend/tests/db/test_models.py` | test_files_mime_type_column | VERIFIED | Asserts mime_type column exists and is nullable |
| `backend/tests/query/test_router.py` | test_search_facets_returns_mime_types | VERIFIED | client_with_db fixture + seeded rows; asserts real mime_types returned |
| `backend/tests/indexer/test_service.py` | test_mime_type_set_on_file | VERIFIED | Asserts File.mime_type populated from ExtractionResult.mime_type during indexing |

---

## Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `backend/app/query/service.py` | `qdrant_client.query_points` | Prefetch + FusionQuery(RRF) | WIRED | Two Prefetch clauses (bm25 + dense), FusionQuery(fusion=Fusion.RRF) |
| `backend/app/query/router.py` | `QueryService` | lazy singleton via _get_query_service() | WIRED | _make_query_service() factory; called per request |
| `backend/app/query/router.py` | `ollama.AsyncClient` | generate(stream=True) | WIRED | AsyncClient(host=...) + client.generate(model=..., prompt=..., stream=True) |
| `backend/app/query/router.py` | `File.mime_type` | select(File.mime_type).distinct() | WIRED | Lines 215-224: DB query for mime_types; not hardcoded |
| `backend/app/indexer/service.py` | `File.mime_type` | mime_type=result.mime_type | WIRED | Line 87: set on File() constructor during _process_file |
| `frontend/src/routes/+page.svelte` | `/api/search` | searchQuery() from $lib/api | WIRED | Import on line 6; allResults = await searchQuery(query) |
| `frontend/src/lib/components/AnswerPanel.svelte` | `/api/search/stream` | EventSource via streamAnswer() | WIRED | Import on line 2; EventSource constructed from streamAnswer() result |
| `frontend/src/lib/components/FilterPanel.svelte` | `/api/search/facets` | getFacets() on mount | WIRED | Import; onMount calls getFacets() |
| `frontend/src/lib/components/ResultCard.svelte` | `/api/open-folder` | openFolder() on button click | WIRED | Import; await openFolder(result.file_path) |
| `frontend/src/lib/components/ResultsList.svelte` | `$lib/types.js SearchResult` | import type | WIRED | Line 2: `import type { SearchResult } from '$lib/types.js'`; each-block on result.file_path |
| `frontend/src/routes/directories/+page.svelte` | `/api/admin/sources` | getSources(), addSource(), deleteSource() | WIRED | All three called from component lifecycle and handlers |
| `frontend/src/routes/directories/+page.svelte` | `/api/index/run/{source_id}` | triggerIndex() | WIRED | handleTrigger() calls triggerIndex(sourceId) |
| `frontend/src/routes/directories/+page.svelte` | `/api/index/status` | getIndexStatus() polled every 2s | WIRED | setInterval(2000) calls refreshStatus() |

---

## Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| QURY-01 | 13-01, 13-02 | Hybrid search (dense + BM25 + RRF + CrossEncoder) | SATISFIED | QueryService.search() implements full 5-stage pipeline |
| QURY-02 | 13-01, 13-02 | Relevance gate + web fallback | SATISFIED | is_relevant() threshold 0.3; web_fallback_search() with DuckDuckGo |
| QURY-03 | 13-01, 13-02 | LLM context assembly (full text or ±5-page window) | SATISFIED | assemble_context() with tiktoken; windowing logic tested |
| QURY-04 | 13-01, 13-03 | Dual-perspective SSE streaming from real Ollama | SATISFIED | GET /api/search/stream with perspective a/b; ollama.AsyncClient.generate() |
| UI-01 | 13-04, 13-05, 13-06, 13-07, 13-08 | All stub/mock data removed from SvelteKit UI | SATISFIED | ResultsList.svelte now imports from $lib/types.js; grep of all frontend/src finds zero stub-data references |
| UI-02 | 13-05 | Search results display real files from Qdrant with correct metadata | SATISFIED | +page.svelte calls searchQuery(); passes SearchResult[] to ResultsList and FilterPanel |
| UI-03 | 13-05 | LLM answer panel streams real Ollama responses | SATISFIED | AnswerPanel.svelte uses EventSource on /api/search/stream |
| UI-04 | 13-07 | User can add, edit, and remove indexed source paths | SATISFIED | /directories page: Add Source form, Remove button, deleteSource() wired |
| UI-05 | 13-07 | User can trigger an index run and see live progress | SATISFIED | Index Now button; triggerIndex(); getIndexStatus() polled every 2s |
| UI-08 | 13-03, 13-06 | Open file folder in Windows Explorer | SATISFIED | ResultCard Open button → openFolder() → POST /api/open-folder → subprocess explorer.exe /select, |
| UI-09 | 13-06, 13-08 | Filter panel wired to real source paths and file types | SATISFIED | Source paths: real Source rows from DB. Mime types: real File.mime_type from DB (migration 0003 adds column; indexer populates it) |

**Orphaned requirements:** None. All 11 phase-13 requirements are claimed by at least one plan.

---

## Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `backend/app/indexer/service.py` | 77 | Comment: "Stages 4–5: CLIP/face — pass-through stubs (Phases 14–15)" | INFO | Expected placeholder — CLIP/face pipeline is out of scope for Phase 13; deferred to Phase 14-15 |

No blocker or warning anti-patterns remain. The one INFO item is an intentional scope deferral, not a gap.

---

## Human Verification Required

### 1. Search results rendering with real API data

**Test:** Log in, submit a search query against indexed local files, and inspect the results list.
**Expected:** Each ResultCard renders with real filename, snippet, and rerank_score. No JavaScript console errors. Re-submitting a different query replaces the list cleanly (no stale cards from previous search).
**Why human:** Svelte 5 keyed-each reconciliation and EventSource lifecycle require live browser execution to confirm correct DOM behavior.

### 2. Directory Manager full add/remove/index flow

**Test:** Navigate to `/directories`. Add a new source path. Verify it appears in the list. Click Remove. Verify it disappears. Click Index Now. Verify status changes to "Running..." and then returns to "Idle".
**Expected:** All operations succeed with live backend (Postgres + Qdrant running).
**Why human:** Requires live backend; GET /api/index/status polling behavior not verifiable statically.

### 3. SSE streaming with real Ollama

**Test:** Submit a search query matching local documents. Observe both AI Summary panels.
**Expected:** Tokens appear progressively in both panels. Panel A (relevance perspective) and Panel B (provenance perspective) show different LLM responses streamed token by token.
**Why human:** Requires running Ollama instance; SSE streaming behavior not verifiable statically.

### 4. Filter panel mime type options with real indexed data

**Test:** Navigate to `/`. After indexing at least one file, inspect the File Type dropdown.
**Expected:** Dropdown shows real mime types (e.g. `application/pdf`, `text/plain`) sourced from the indexed files table — not just "All Types".
**Why human:** Requires indexed files with mime_type column populated; cannot verify non-empty facets response without live backend data.

---

## Gaps Summary

No gaps remain. Both gaps from the initial verification were closed by plan 13-08 (commit `63307cc`):

**Gap 1 — ResultsList.svelte stub-data residue (UI-01): CLOSED**
`ResultsList.svelte` now imports `SearchResult` from `$lib/types.js` (not `stub-data.js`) and uses `result.file_path` as the each-block key. A vitest test (`ResultsList.test.ts`) with 3 assertions confirms the fix including keyed-each reconciliation.

**Gap 2 — GET /api/search/facets always returning mime_types: [] (UI-09): CLOSED**
The facets endpoint now executes `select(File.mime_type).where(File.source_id.in_(allowed), File.mime_type.isnot(None)).distinct()`. The `File` model has a `mime_type` column (migration 0003, committed atomically). The `IndexerService._process_file` method sets `mime_type=result.mime_type` on new File rows. Three backend tests confirm all three links in the chain.

Phase 13 goal achievement is now fully verified at the static analysis level. Runtime verification with a live backend is the remaining step (human_needed items above).

---

_Verified: 2026-03-12T23:58:00Z_
_Verifier: Claude (gsd-verifier)_
_Re-verification: Yes — after gap closure plan 13-08_
