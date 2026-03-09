---
phase: 06-file-crawling
plan: "03"
subsystem: crawl
tags: [sqlalchemy, sqlite, upsert, crawl, fastapi, router, indexrun]

requires:
  - phase: 06-file-crawling/06-01
    provides: RED-phase test stubs for CrawlService (test_service.py)
  - phase: 06-file-crawling/06-02
    provides: FileScanner, compute_hash, CrawlConfig, load_crawl_config

provides:
  - CrawlService.crawl(roots, exclusions) orchestrating full crawl lifecycle
  - CrawlService._scan_paths() for monkeypatching in tests
  - POST /api/crawl endpoint returning stats dict
  - backend/data/crawl_config.json default config (gitignored, user-editable)

affects: []

tech-stack:
  added: []
  patterns:
    - "SQLite on_conflict_do_update targeting path unique constraint for upsert"
    - "synchronize_session=fetch on bulk delete with IN clause"
    - "try/finally guarantees IndexRun.finished_at set even on crash"
    - "mtime fast-path skips hashing on unchanged files"
    - "Separated _scan_paths() method to enable monkeypatching in test_index_run_failure"

key-files:
  created:
    - backend/app/crawl/service.py
    - backend/app/routers/crawl.py
    - backend/data/crawl_config.json (gitignored)
  modified:
    - backend/app/main.py
    - backend/data/.gitignore

key-decisions:
  - "CrawlService.crawl() accepts roots list directly (not via load_crawl_config()) — tests pass paths as args, not via config file"
  - "Stats returned as plain dict (not CrawlStats object) — test_service.py accesses stats['new'] etc. with dict subscript"
  - "crawl_config.json placed in backend/data/ (not repo-root data/) — load_crawl_config defaults to ./data/crawl_config.json from CWD which is backend/"
  - "POST /api/crawl router reads config to get paths/exclusions and passes them to CrawlService.crawl()"

requirements-completed: [CRAWL-01, CRAWL-02, CRAWL-03, CRAWL-04]

duration: 4min
completed: 2026-03-09
---

# Phase 6 Plan 03: File Crawling GREEN (CrawlService + API) Summary

**CrawlService with SQLite upsert, cascade delete, IndexRun lifecycle, and POST /api/crawl endpoint — 12 crawl tests GREEN, 37 total tests passing**

## Performance

- **Duration:** 4 min
- **Started:** 2026-03-09T06:58:05Z
- **Completed:** 2026-03-09T07:02:07Z
- **Tasks:** 2
- **Files modified:** 5

## Accomplishments

- CrawlService.crawl() orchestrates full crawl: scan, classify (new/modified/unchanged), SQLite upsert via on_conflict_do_update, bulk delete with cascade, IndexRun lifecycle with try/finally
- mtime fast-path avoids redundant SHA-256 hashing on unchanged files
- _scan_paths() separated as dedicated method enabling monkeypatching in test_index_run_failure
- POST /api/crawl synchronous endpoint reading load_crawl_config() for paths and exclusions
- crawl router registered in main.py under /api prefix
- backend/data/crawl_config.json default config with empty paths array, added to .gitignore (user-specific)
- All 12 crawl tests GREEN, 37 total tests passing, no regressions

## Task Commits

Each task was committed atomically:

1. **Task 1: Implement CrawlService (service.py)** - `460a375` (feat)
2. **Task 2: Wire POST /api/crawl endpoint + config** - `854a8d4` (feat)

**Plan metadata:** (docs commit below)

## Files Created/Modified

- `backend/app/crawl/service.py` - CrawlService with crawl(), _scan_paths(), _upsert_file() and CrawlStats dataclass
- `backend/app/routers/crawl.py` - FastAPI router with synchronous POST /api/crawl endpoint
- `backend/app/main.py` - Added crawl router import and include_router registration
- `backend/data/crawl_config.json` - Default runtime config (empty paths, standard exclusions) — gitignored
- `backend/data/.gitignore` - Added crawl_config.json to exclusions

## Decisions Made

- `CrawlService.crawl(roots, exclusions)` accepts roots and exclusions as parameters (not calling load_crawl_config internally) — the tests pass paths directly as `service.crawl([file_tree])` and the plan's `run()` method would not match test contracts. The router calls load_crawl_config() and passes values to crawl().
- Stats returned as plain `dict` (via `CrawlStats.to_dict()`) — test_service.py uses `stats["new"]` dict subscript access, not attribute access.
- `crawl_config.json` placed in `backend/data/` (not repo-root `data/`) — load_crawl_config() defaults to `./data/crawl_config.json` relative to CWD; when running `uv run --directory backend`, CWD is the backend directory.
- Router uses synchronous `def` (not `async def`) — consistent with the sync SQLAlchemy engine decision from Phase 3.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] CrawlService API mismatch — plan shows run() with no args; tests call crawl([roots])**
- **Found during:** Task 1 (pre-implementation review of test_service.py)
- **Issue:** All 5 test_service.py tests call `service.crawl([file_tree])` with a list of roots. The plan specified `run(session)` taking no extra args (and session passed in __init__). Tests also monkeypatch `service._scan_paths` requiring that method name.
- **Fix:** Implemented `crawl(roots, exclusions)` instead of `run()`, with `_scan_paths(roots, exclusions)` as a separate delegating method
- **Files modified:** backend/app/crawl/service.py
- **Verification:** All 5 test_service.py tests pass
- **Committed in:** 460a375 (Task 1 commit)

**2. [Rule 1 - Bug] Stats return type mismatch — tests use dict subscript; plan returned CrawlStats object**
- **Found during:** Task 1 (test review)
- **Issue:** Tests access `stats["new"]`, `stats["modified"]` etc. with dict subscript, not `stats.new` attribute access
- **Fix:** `crawl()` returns `stats.to_dict()` (plain dict); CrawlStats dataclass kept internally for clean accumulation
- **Files modified:** backend/app/crawl/service.py
- **Verification:** All 5 test_service.py tests pass
- **Committed in:** 460a375 (Task 1 commit)

**3. [Rule 1 - Bug] crawl_config.json location — repo-root data/ vs backend/data/**
- **Found during:** Task 2 (implementing router and config)
- **Issue:** Plan specified `data/crawl_config.json` at repo root. load_crawl_config() defaults to `./data/crawl_config.json` from CWD; `uv run --directory backend` sets CWD to `backend/`, so the correct location is `backend/data/crawl_config.json`
- **Fix:** Created file in `backend/data/` where the backend process will find it; added to `backend/data/.gitignore`
- **Files modified:** backend/data/.gitignore, backend/data/crawl_config.json (gitignored)
- **Committed in:** 854a8d4 (Task 2 commit)

---

**Total deviations:** 3 auto-fixed (3 Rule 1 - API/contract mismatches between plan spec and actual test contracts)
**Impact on plan:** All fixes align implementation to test contracts from plan 01. No scope creep.

## Self-Check

- `backend/app/crawl/service.py` — exists and tested
- `backend/app/routers/crawl.py` — exists, route verified
- `backend/app/main.py` — crawl router registered
- `backend/data/crawl_config.json` — exists on disk (gitignored)
- Task commits: 460a375, 854a8d4 — both in git log

## Self-Check: PASSED

All files created, all commits exist, 37/37 tests passing, /api/crawl route verified.

## Next Phase Readiness

- Full file crawling pipeline is complete: config loading, filesystem scanning, SQLite upsert/delete, HTTP trigger
- Phase 7 (text extraction/chunking) can import CrawlService or use File records directly via SQLAlchemy
- IndexRun table tracks crawl history; stats dict available for API consumers
