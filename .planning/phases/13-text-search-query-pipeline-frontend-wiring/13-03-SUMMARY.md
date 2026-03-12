---
phase: 13-text-search-query-pipeline-frontend-wiring
plan: "03"
subsystem: query-router
tags: [fastapi, sse, streaming, ollama, subprocess, tdd, hybrid-search, open-folder]

# Dependency graph
requires:
  - phase: 13-text-search-query-pipeline-frontend-wiring
    plan: "02"
    provides: QueryService, SearchHit, is_relevant(), web_fallback_search()
  - phase: 10-schema-auth-foundation
    provides: PermissionFilteredQuery, get_current_user, Source model
provides:
  - backend/app/query/router.py: FastAPI router with POST /search, GET /search/stream, GET /search/facets, POST /open-folder
  - backend/app/main.py: query router registered under /api prefix
  - 3 previously skipped router stubs now green (QURY-04, UI-08)
affects:
  - 13-04+ (Frontend wiring — depends on /api/search, /api/search/stream, /api/open-folder)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - FastAPI 0.135 async-generator SSE pattern — endpoint IS the generator (no EventSourceResponse wrapper)
    - run_in_threadpool for sync Qdrant calls inside async SSE endpoint
    - Module-level QueryService singleton with lazy init (_query_service: None)
    - Dependency override pattern for PermissionFilteredQuery in TestClient tests
    - Two prompt helpers (build_prompt_a/b) for Ollama perspective switching

key-files:
  created:
    - backend/app/query/router.py
  modified:
    - backend/app/main.py
    - backend/tests/query/test_router.py

key-decisions:
  - "FastAPI 0.135 SSE: endpoint must be an async generator (yield ServerSentEvent) — returning EventSourceResponse(generator()) fails with coroutine-not-iterable error"
  - "ollama.AsyncClient.generate(stream=True) returns an async generator directly — do NOT await it (unlike older Ollama API)"
  - "_query_service module-level None singleton — tests patch app.query.router._query_service directly; _get_query_service() sees patched value via global"
  - "File model has no mime_type column in v2.0 schema — facets returns empty mime_types list; future migration needed"

# Metrics
duration: 5min
completed: 2026-03-12
---

# Phase 13 Plan 03: Query Router (SSE + Open-Folder) Summary

**FastAPI query router with 4 endpoints: POST /search, GET /search/stream (SSE), GET /search/facets, POST /open-folder — all 3 Wave 0 router stubs now green using FastAPI 0.135 async-generator SSE pattern**

## Performance

- **Duration:** ~5 min
- **Started:** 2026-03-12T18:49:55Z
- **Completed:** 2026-03-12T18:55:00Z
- **Tasks:** 2 (RED + GREEN; REFACTOR: no changes needed)
- **Files modified:** 3

## Accomplishments

- Implemented `backend/app/query/router.py` with 4 endpoints wired to QueryService, Ollama, and subprocess
- Converted SSE endpoint to FastAPI 0.135 async-generator pattern (endpoint yields ServerSentEvent directly)
- Built two prompt helpers: `build_prompt_a` (relevance focus) and `build_prompt_b` (provenance/timeline)
- Wired query router into `main.py` under `/api` prefix
- Replaced 3 Wave 0 skipped test stubs with real implementations
- Full query suite: 11 passed, 0 skipped, 0 failed
- Full test suite: 116 passed, 1 pre-existing failure (unrelated), 0 new failures

## Task Commits

1. **RED: Failing router tests** - `64d406d` (test)
2. **GREEN: Query router implementation + main.py wiring** - `6a92ddf` (feat)

## Files Created/Modified

- `backend/app/query/router.py` — 4 endpoints: POST /search, GET /search/stream, GET /search/facets, POST /open-folder
- `backend/app/main.py` — added query router import + `app.include_router(query_router.router, prefix="/api")`
- `backend/tests/query/test_router.py` — 3 real test implementations replacing Wave 0 skips

## Decisions Made

- FastAPI 0.135 changed SSE handling: `response_class=EventSourceResponse` on an async-generator endpoint causes FastAPI to stream the yields as SSE. The older pattern of `return EventSourceResponse(generate())` fails with `coroutine not iterable` because FastAPI's routing layer tries to iterate the returned `EventSourceResponse` as a generator.
- `ollama.AsyncClient.generate(stream=True)` is itself an async generator — do NOT `await` it. The `await` pattern only worked in older Ollama SDK versions.
- Module-level `_query_service = None` with `_get_query_service()` lazy init — tests patch `app.query.router._query_service` directly; since Python's `global` statement reads the same module namespace, patching the attribute is equivalent to replacing the global.
- `File` model has no `mime_type` column — facets endpoint returns `mime_types: []`. This is not a blocker for the plan's core functionality; the column can be added in a later schema migration.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] FastAPI 0.135 SSE pattern change**
- **Found during:** Task 2 (GREEN)
- **Issue:** RESEARCH.md documented the old `return EventSourceResponse(generate())` pattern. FastAPI 0.135 processes `response_class=EventSourceResponse` endpoints differently — the endpoint must be an async generator itself (using `yield`), not a function that returns an `EventSourceResponse`.
- **Fix:** Converted `search_stream` from a regular async function returning `EventSourceResponse(generate())` to an async generator that directly yields `ServerSentEvent` objects.
- **Files modified:** `backend/app/query/router.py`
- **Commit:** `6a92ddf`

**2. [Rule 1 - Bug] Ollama generate() await error**
- **Found during:** Task 2 (GREEN) — second test run
- **Issue:** `async for chunk in await client.generate(...)` raised `TypeError: object async_generator can't be used in 'await' expression`. The mock `_fake_generate` is an async generator function; calling it returns an async generator (not a coroutine). The real Ollama streaming API also returns an async generator directly.
- **Fix:** Removed `await` before `client.generate(...)` — now `async for chunk in client.generate(...)`.
- **Files modified:** `backend/app/query/router.py`
- **Commit:** `6a92ddf`

**3. [Rule 2 - Missing functionality] File.mime_type not in DB schema**
- **Found during:** Task 2 (GREEN) — schema inspection
- **Issue:** Plan specified `GET /api/search/facets` returns `mime_types` from File model, but `File` has no `mime_type` column in v2.0 schema.
- **Fix:** Facets endpoint returns `mime_types: []` gracefully. Logged for future schema migration.
- **Files modified:** `backend/app/query/router.py`
- **Commit:** `6a92ddf`

## Success Criteria Verification

- `backend/app/query/router.py` exists with 4 endpoint functions: PASS
- `python -m pytest tests/query/ -v` shows 11 passed, 0 skipped, 0 failed: PASS
- `main.py` imports and includes query router under `/api` prefix: PASS
- `grep confirms run_in_threadpool` is used for Qdrant calls in async endpoints: PASS
- `grep confirms subprocess.run(["explorer.exe", "/select,"` pattern: PASS

## Self-Check: PASSED

- `backend/app/query/router.py`: FOUND
- `backend/app/main.py` updated with query router: CONFIRMED
- Commits `64d406d` (RED) and `6a92ddf` (GREEN): FOUND
- 11 passed, 0 skipped in tests/query/: CONFIRMED
