---
phase: 12-text-indexing-pipeline
plan: 03
subsystem: indexer
tags: [apscheduler, sqlalchemy, incremental-indexing, pipeline, embedding, qdrant]

# Dependency graph
requires:
  - phase: 12-02
    provides: LocalSourceConnector (file discovery) and EmbedPipeline (Qdrant upsert)
  - phase: 11-content-extraction-engine
    provides: ExtractorDispatcher.extract(path) returning ExtractionResult with chunks
  - phase: 10-schema-auth-foundation
    provides: SQLAlchemy models (File, Chunk, Source)
provides:
  - IndexerService: full 9-stage pipeline orchestrator (discover, extract, embed, persist)
  - build_scheduler: APScheduler 3.x BackgroundScheduler factory with interval trigger
  - IndexRunStatus dataclass and status_registry for per-source run tracking
  - Incremental indexing: mtime-based skip and clock-drift detection
  - INDX-02 enforcement: no raw text in SQLite Chunk or File rows
affects:
  - 12-04 (router wraps IndexerService and build_scheduler)
  - 13-search-api (depends on Chunk rows and Qdrant points written here)

# Tech tracking
tech-stack:
  added: [apscheduler>=3.11,<4.0]
  patterns:
    - TDD (RED-GREEN-COMMIT cycle)
    - Incremental indexing with mtime fast-path and SHA-256 hash clock-drift guard
    - Module-level status_registry for lightweight in-memory per-source status
    - payload MUST NOT contain 'text' key (INDX-02) — enforced in upsert_chunk assertion

key-files:
  created:
    - backend/app/indexer/status.py
    - backend/app/indexer/service.py
    - backend/app/indexer/scheduler.py
  modified:
    - backend/app/indexer/__init__.py
    - backend/tests/indexer/test_service.py
    - backend/tests/indexer/test_scheduler.py

key-decisions:
  - "IndexerService._process_file() returns bool (skipped=True/False) instead of instance variable — cleaner than self._was_skipped"
  - "APScheduler shutdown() raises SchedulerNotRunningError if called before start() — test_scheduler_job_registered skips shutdown since scheduler was never started"
  - "MockEmbedPipeline in test_service.py bypasses EmbedPipeline entirely — avoids needing live Qdrant or fastembed in service tests"

patterns-established:
  - "IndexerService receives session, extractor, embed_pipeline as constructor args — no global state"
  - "Incremental logic: mtime fast-path first, then hash comparison for clock-drift, then full re-index"
  - "Chunk cleanup before re-index: session.query(Chunk).filter_by(file_id=...).delete() followed by flush"

requirements-completed: [INDX-01, INDX-04, INDX-05]

# Metrics
duration: 2min
completed: 2026-03-12
---

# Phase 12 Plan 03: IndexerService + APScheduler Integration Summary

**IndexerService orchestrates full 9-stage pipeline (discover, extract, embed, persist) with mtime/hash incremental gating; APScheduler 3.x BackgroundScheduler runs it periodically**

## Performance

- **Duration:** 2 min
- **Started:** 2026-03-12T07:35:31Z
- **Completed:** 2026-03-12T07:37:31Z
- **Tasks:** 2 (TDD: RED + GREEN)
- **Files modified:** 6

## Accomplishments

- IndexerService with 9-stage pipeline: LocalSourceConnector discovery, ExtractorDispatcher extraction, EmbedPipeline upsert, Chunk row persistence
- Incremental indexing: mtime unchanged → skip entirely; mtime changed + hash same (clock drift) → update mtime only, no re-embed
- Stale chunk cleanup before re-indexing: DELETE old chunks before writing new ones to prevent orphaned rows
- INDX-02 compliance: payload passed to upsert_chunk never contains a 'text' key (enforced by EmbedPipeline assertion)
- APScheduler 3.x BackgroundScheduler via build_scheduler() factory with INDEX_INTERVAL_HOURS env var
- IndexRunStatus dataclass with module-level status_registry for per-source tracking
- Full indexer test suite: 9 passed, 2 skipped (router stubs for Plan 04)

## Task Commits

1. **Task 1 (RED): Failing tests** - `bb8c1f3` (test)
2. **Task 2 (GREEN): Implementation** - `b0f1902` (feat)

## Files Created/Modified

- `backend/app/indexer/status.py` - IndexRunStatus dataclass and status_registry dict
- `backend/app/indexer/service.py` - IndexerService with full 9-stage pipeline and incremental logic
- `backend/app/indexer/scheduler.py` - build_scheduler() APScheduler 3.x BackgroundScheduler factory
- `backend/app/indexer/__init__.py` - Updated exports (IndexerService, build_scheduler, IndexRunStatus, status_registry)
- `backend/tests/indexer/test_service.py` - 4 service tests (full pipeline, no raw content, incremental skip, clock drift)
- `backend/tests/indexer/test_scheduler.py` - 2 scheduler tests (job registered, starts and stops)

## Decisions Made

- `_process_file()` returns `bool` (skipped=True/False) rather than setting `self._was_skipped` instance variable — avoids mutable state on self between calls
- `test_scheduler_job_registered` does not call `scheduler.shutdown()` since APScheduler raises `SchedulerNotRunningError` if shutdown is called before start — scheduler state verified via `get_jobs()` without start/stop overhead
- `MockEmbedPipeline` in service tests bypasses actual EmbedPipeline entirely (no Qdrant, no fastembed) — verifies IndexerService orchestration in isolation

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed test_scheduler_job_registered calling shutdown on non-started scheduler**
- **Found during:** Task 2 (GREEN — running tests)
- **Issue:** APScheduler 3.x raises `SchedulerNotRunningError` when `shutdown()` is called on a scheduler that was never started; test cleanup was calling `scheduler.shutdown(wait=False)` in finally block
- **Fix:** Removed the shutdown call from `test_scheduler_job_registered` since the scheduler is never started in that test; added comment clarifying no cleanup needed
- **Files modified:** `backend/tests/indexer/test_scheduler.py`
- **Verification:** Both scheduler tests pass with 0 errors
- **Committed in:** b0f1902 (Task 2 GREEN commit)

---

**Total deviations:** 1 auto-fixed (Rule 1 - Bug)
**Impact on plan:** Minor test cleanup; no scope creep. Plan semantics unchanged.

## Issues Encountered

None beyond the auto-fixed scheduler test bug above.

## Next Phase Readiness

- IndexerService is fully operational and tested — Plan 04 (HTTP router) can wrap it directly
- build_scheduler() ready for wiring into FastAPI lifespan events
- status_registry ready for a GET /index/status endpoint
- 2 skipped router tests in test_service/test_scheduler will be implemented in Plan 04

---
*Phase: 12-text-indexing-pipeline*
*Completed: 2026-03-12*
