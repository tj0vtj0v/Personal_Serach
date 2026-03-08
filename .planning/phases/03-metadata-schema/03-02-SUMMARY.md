---
phase: 03-metadata-schema
plan: 02
subsystem: database
tags: [sqlalchemy, fastapi, lifespan, version-check, embedding-model, sqlite]

# Dependency graph
requires:
  - phase: 03-01
    provides: SQLAlchemy models (File, Chunk, IndexRun), SessionLocal session factory, in-memory SQLite test fixtures

provides:
  - check_embedding_model_version() function in backend/app/db/version_check.py
  - FastAPI lifespan context manager wiring in backend/app/main.py
  - Unit tests covering mismatch, match, and empty-DB startup scenarios

affects:
  - 04-file-watcher (any phase that indexes chunks will trigger the version check on next startup)
  - 05-embedding (embedding model selection will be compared against stored versions)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - FastAPI lifespan context manager (asynccontextmanager) for startup/shutdown logic
    - Module-level constants for env vars (CURRENT_EMBEDDING_MODEL) patched in tests via monkeypatch.setattr
    - FakeSessionLocal context manager pattern for injecting test sessions without hitting real DB

key-files:
  created:
    - backend/app/db/version_check.py
    - backend/tests/db/test_version_check.py
  modified:
    - backend/app/main.py

key-decisions:
  - "lifespan asynccontextmanager used instead of deprecated @app.on_event('startup')"
  - "CURRENT_EMBEDDING_MODEL set as module-level constant from os.getenv — enables monkeypatch.setattr in tests without re-importing"
  - "Base.metadata.create_all kept in lifespan as dev safety net; production uses alembic upgrade head"
  - "SELECT DISTINCT embedding_model_version query avoids loading all chunk rows — O(distinct models) not O(chunks)"

patterns-established:
  - "Pattern: Module-level env var constants (CURRENT_EMBEDDING_MODEL) enable monkeypatching without env var reload"
  - "Pattern: FakeSessionLocal context manager class wraps test session to satisfy 'with SessionLocal() as session' contract"

requirements-completed: [INFRA-06]

# Metrics
duration: 5min
completed: 2026-03-08
---

# Phase 03 Plan 02: Embedding Model Version Check Summary

**Startup embedding model mismatch detector using SQLAlchemy DISTINCT query, wired into FastAPI via asynccontextmanager lifespan hook with 9 passing tests**

## Performance

- **Duration:** 5 min
- **Started:** 2026-03-08T10:53:56Z
- **Completed:** 2026-03-08T10:58:56Z
- **Tasks:** 2 (TDD: RED then GREEN)
- **Files modified:** 3

## Accomplishments
- Implemented check_embedding_model_version() with three behavioral branches: mismatch WARNING, match INFO, empty-DB INFO (skipped)
- Replaced bare FastAPI app instantiation with asynccontextmanager lifespan running DB safety-net init + version check on startup
- All 9 tests pass: 4 model schema tests, 3 version check tests, 2 health tests — zero failures, no DeprecationWarnings about on_event

## Task Commits

Each task was committed atomically:

1. **Task 1: Write version_check tests (RED phase)** - `769eaa4` (test)
2. **Task 2: Implement version_check module + lifespan wiring (GREEN phase)** - `5522aaa` (feat)

_Note: TDD tasks have two commits (test RED → feat GREEN)_

## Files Created/Modified
- `backend/app/db/version_check.py` - check_embedding_model_version() — queries DISTINCT embedding_model_version from chunks, logs WARNING on mismatch / INFO on match or empty
- `backend/app/main.py` - Added asynccontextmanager lifespan hook; Base.metadata.create_all safety net + version check on startup
- `backend/tests/db/test_version_check.py` - Three unit tests: mismatch warning, no mismatch, empty DB — all use FakeSessionLocal injection pattern

## Decisions Made
- Used `lifespan` asynccontextmanager (not deprecated `@app.on_event`) — required since FastAPI 0.95.0
- CURRENT_EMBEDDING_MODEL stored as module-level constant so tests can patch it via `monkeypatch.setattr(vc_module, "CURRENT_EMBEDDING_MODEL", ...)` without needing to re-import
- SELECT DISTINCT query keeps startup overhead minimal — only fetches unique model names, not all chunk rows

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Version check module ready; it will automatically fire on every backend startup
- When chunk indexing is implemented (phase 04+), stored embedding_model_version values will be compared against EMBEDDING_MODEL env var
- Fresh DB (no chunks) correctly skips the check and logs INFO — no false warnings on first run

---
*Phase: 03-metadata-schema*
*Completed: 2026-03-08*
