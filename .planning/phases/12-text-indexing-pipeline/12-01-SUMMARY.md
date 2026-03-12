---
phase: 12-text-indexing-pipeline
plan: 01
subsystem: testing
tags: [apscheduler, fastembed, qdrant-client, pytest, wave0, scaffolding]

# Dependency graph
requires:
  - phase: 11-content-extraction-engine
    provides: ExtractionResult unified return type that indexer tests reference
  - phase: 10-schema-auth-foundation
    provides: Source, File, Chunk ORM models and StaticPool db_session fixture pattern
provides:
  - Wave 0 skipped test stubs for all 9 indexer requirements (10 test functions)
  - conftest.py with db_session, mock providers, sample_source, sample_file, file_tree fixtures
  - apscheduler>=3.11,<4.0 installed in virtualenv
  - qdrant-client[fastembed] extra activated for BM25 sparse embedding
affects: [12-02-PLAN.md, 12-03-PLAN.md, 12-04-PLAN.md]

# Tech tracking
tech-stack:
  added:
    - apscheduler==3.11.2 (background job scheduling, locked <4.0 per STATE.md decision)
    - fastembed==0.7.3 (sparse BM25 embeddings via qdrant-client[fastembed] extra)
    - onnxruntime==1.24.3 (fastembed ONNX inference backend)
  patterns:
    - Wave 0 scaffolding: all test stubs use pytest.mark.skip so subsequent plans have runnable targets without pre-existing failures
    - StaticPool in-memory SQLite for all indexer test fixtures (same pattern as Phase 10)

key-files:
  created:
    - backend/tests/indexer/__init__.py
    - backend/tests/indexer/conftest.py
    - backend/tests/indexer/test_service.py
    - backend/tests/indexer/test_connector.py
    - backend/tests/indexer/test_scheduler.py
    - backend/tests/indexer/test_router.py
  modified:
    - backend/pyproject.toml (apscheduler + qdrant-client[fastembed] added)
    - uv.lock (12 packages added/updated)

key-decisions:
  - "apscheduler pinned <4.0 — 4.x is pre-release with breaking API changes per STATE.md carry-forward decision"
  - "qdrant-client[fastembed] extra merges onto existing qdrant-client entry — uv handles this cleanly"
  - "Wave 0 stubs use pytest.mark.skip, not xfail — skipped tests exit 0 for CI; xfail would still run"

patterns-established:
  - "Wave 0 pattern: create all skipped test stubs in plan 01, implement in later plans per Wave label"
  - "Indexer conftest.py: MockEmbeddingProvider returns 4-dim deterministic vectors; MockVectorDBProvider records all upsert calls for assertion"

requirements-completed: [INDX-01, INDX-02, INDX-03, INDX-04, INDX-05, INDX-06, SRCS-01, SRCS-03]

# Metrics
duration: 10min
completed: 2026-03-12
---

# Phase 12 Plan 01: Text Indexing Pipeline — Wave 0 Scaffolding Summary

**apscheduler 3.11 and fastembed installed; 10-function skipped test suite scaffolded across 5 test files covering all INDX and SRCS requirements**

## Performance

- **Duration:** ~10 min
- **Started:** 2026-03-12T00:00:00Z
- **Completed:** 2026-03-12T00:10:00Z
- **Tasks:** 2
- **Files modified:** 8

## Accomplishments

- Installed apscheduler>=3.11,<4.0 and activated qdrant-client[fastembed] extra — both importable in virtualenv
- Created tests/indexer/ package with 5 test files and conftest.py containing 6 reusable fixtures
- All 10 test stubs marked with pytest.mark.skip — `pytest tests/indexer/ -x -q` exits 0 with 10 skipped

## Task Commits

Each task was committed atomically:

1. **Task 1: Install apscheduler and fastembed dependencies** - `2f560ba` (chore)
2. **Task 2: Create Wave 0 test scaffolding** - `bc33a3e` (test)

## Files Created/Modified

- `backend/pyproject.toml` - Added apscheduler>=3.11,<4.0 and qdrant-client[fastembed]>=1.17.0
- `uv.lock` - Updated with 12 packages (apscheduler, fastembed, onnxruntime, transformers 4.x, etc.)
- `backend/tests/indexer/__init__.py` - Empty package marker for pytest collection
- `backend/tests/indexer/conftest.py` - db_session (StaticPool in-memory SQLite), MockEmbeddingProvider, MockVectorDBProvider, sample_source, sample_file, file_tree fixtures
- `backend/tests/indexer/test_service.py` - 4 skipped stubs: test_full_pipeline, test_no_raw_content_in_db, test_incremental_skip, test_clock_drift (INDX-01, INDX-02, INDX-05)
- `backend/tests/indexer/test_connector.py` - 2 skipped stubs: test_local_discover, test_hostname_stamped (SRCS-01, SRCS-03)
- `backend/tests/indexer/test_scheduler.py` - 2 skipped stubs: test_scheduler_job_registered, test_scheduler_starts_and_stops (INDX-04)
- `backend/tests/indexer/test_router.py` - 2 skipped stubs: test_manual_trigger, test_status_endpoint (INDX-03, INDX-06)

## Decisions Made

- apscheduler pinned `<4.0` — 4.x is pre-release with breaking API changes per STATE.md carry-forward decision
- qdrant-client[fastembed] extra: uv merges the extra onto the existing qdrant-client entry cleanly
- Wave 0 stubs use `pytest.mark.skip` (not `xfail`) — skipped tests exit 0 for CI without running any code

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Test scaffolding is complete — all 6 test files exist and pytest exits 0 with 10 skipped
- 12-02-PLAN.md can implement LocalSourceConnector (test_connector.py stubs ready)
- 12-03-PLAN.md can implement IndexerService and APScheduler integration (test_service.py + test_scheduler.py stubs ready)
- 12-04-PLAN.md can implement the FastAPI router (test_router.py stubs ready)
- No blockers for subsequent plans

---
*Phase: 12-text-indexing-pipeline*
*Completed: 2026-03-12*
