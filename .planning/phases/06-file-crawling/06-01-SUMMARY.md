---
phase: 06-file-crawling
plan: 01
subsystem: testing
tags: [pytest, tdd, crawl, filesystem, sqlalchemy, sqlite]

requires:
  - phase: 03-metadata-schema
    provides: File, Chunk, IndexRun SQLAlchemy models and in-memory DB fixture pattern

provides:
  - backend/app/crawl/__init__.py package marker enabling crawl subpackage
  - backend/tests/crawl/ test package with conftest, db_session, and file_tree fixtures
  - 12 RED-phase test stubs specifying contracts for CrawlConfig, FileScanner, and CrawlService

affects:
  - 06-02 (GREEN phase — must implement modules to make these tests pass)
  - 06-03 (CrawlService GREEN phase — test_service.py stubs define service API)

tech-stack:
  added: []
  patterns:
    - "TDD RED: imports deferred inside test function bodies so pytest collects without crashing on missing modules"
    - "file_tree fixture: pytest tmp_path tree with included and excluded dirs for scanner contract tests"
    - "In-memory DB session pattern reused from tests/db/conftest.py verbatim"

key-files:
  created:
    - backend/app/crawl/__init__.py
    - backend/tests/crawl/__init__.py
    - backend/tests/crawl/conftest.py
    - backend/tests/crawl/test_config.py
    - backend/tests/crawl/test_scanner.py
    - backend/tests/crawl/test_service.py
  modified: []

key-decisions:
  - "Deferred imports inside test function bodies — avoids collection-time ImportError while preserving meaningful RED failure"
  - "12 tests total (3 config + 4 scanner + 5 service) — plan stated 13 but behavior section specifies exactly 12 named behaviors"
  - "file_tree fixture includes Thumbs.db at root and excluded subdirectories to cover both dir and filename exclusion patterns"
  - "test_index_run_failure uses monkeypatch on service._scan_paths to simulate crash without needing real broken filesystem"

patterns-established:
  - "Pattern: deferred imports in TDD RED stubs — from app.crawl.X import Y placed inside function body, not at module level"

requirements-completed:
  - CRAWL-01
  - CRAWL-02
  - CRAWL-03
  - CRAWL-04

duration: 5min
completed: 2026-03-09
---

# Phase 6 Plan 01: File Crawling TDD RED Phase Summary

**12 failing test stubs with in-memory DB and file_tree fixtures that define the full contract for CrawlConfig, FileScanner, and CrawlService — no production code written.**

## Performance

- **Duration:** 5 min
- **Started:** 2026-03-09T12:04:19Z
- **Completed:** 2026-03-09T12:09:00Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments

- Created `app/crawl` package marker enabling the subpackage for plans 02 and 03
- Created `tests/crawl` package with conftest providing `db_session` (in-memory SQLite + foreign keys) and `file_tree` (realistic tmp_path tree with included and excluded directories)
- Wrote 12 RED-phase test stubs across 3 files — all fail with `ModuleNotFoundError` at import time inside function bodies, confirming clean RED state
- Defined exact behavioral contracts for `load_crawl_config`, `FileScanner.scan`/`scan_many`, and `CrawlService.crawl` that plans 02/03 must satisfy

## Task Commits

Each task was committed atomically:

1. **Task 1: Test package scaffold + conftest** - `c002667` (chore)
2. **Task 2: RED — failing test stubs for CrawlConfig, FileScanner, CrawlService** - `6ee0bfb` (test)

## Files Created/Modified

- `backend/app/crawl/__init__.py` — Package marker for the crawl module
- `backend/tests/crawl/__init__.py` — Package marker for the crawl test suite
- `backend/tests/crawl/conftest.py` — db_engine, db_session (in-memory SQLite with FK enforcement), and file_tree fixtures
- `backend/tests/crawl/test_config.py` — 3 stubs: load from JSON, missing file returns empty, DEFAULT_EXCLUSIONS applied
- `backend/tests/crawl/test_scanner.py` — 4 stubs: single-root discover, multi-root union, dir exclusions, filename exclusions
- `backend/tests/crawl/test_service.py` — 5 stubs: unchanged skipped, modified hash updated, deleted file cascade, IndexRun stats, IndexRun failure

## Decisions Made

- **Deferred imports inside function bodies:** `from app.crawl.X import Y` placed inside each test function rather than at module top — pytest collects all 12 tests without collection-time errors while still producing `ModuleNotFoundError` at runtime (clean RED state).
- **12 not 13 tests:** The plan objective mentions "10 planned tests" and the done criterion mentions "13 tests" but the `<behavior>` section specifies exactly 3+4+5=12 named behaviors. Implemented exactly what the behavior section specifies.
- **`_scan_paths` as the monkeypatch target for failure test:** `test_index_run_failure` patches `service._scan_paths` to raise `RuntimeError` — this requires the GREEN implementation to expose that internal method name. Documented so plan 03 author is aware.

## Deviations from Plan

None — plan executed exactly as written. The behavior section specifies 12 tests; all 12 were implemented as stubs with deferred imports per the plan's stated pattern.

## Issues Encountered

None.

## User Setup Required

None — no external service configuration required.

## Next Phase Readiness

- All 12 RED stubs are in place; `pytest tests/crawl/ --collect-only` shows all tests with no errors
- Plan 02 must implement `app/crawl/config.py` (CrawlConfig, load_crawl_config, DEFAULT_EXCLUSIONS) and `app/crawl/scanner.py` (FileScanner with scan/scan_many) to turn 7 tests green
- Plan 03 must implement `app/crawl/service.py` (CrawlService with crawl and _scan_paths) to turn 5 tests green
- `test_index_run_failure` requires the service to expose `_scan_paths` as a patchable method

---
*Phase: 06-file-crawling*
*Completed: 2026-03-09*
