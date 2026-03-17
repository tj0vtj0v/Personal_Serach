---
phase: 16-ssh-source-connector
plan: "02"
subsystem: indexer
tags: [ssh, paramiko, indexer, deletion-detection, canonical-path, qdrant]

# Dependency graph
requires:
  - phase: 16-ssh-source-connector/16-01
    provides: [SSHSourceConnector, RemoteFileInfo, load_ssh_creds, EmbedPipeline.delete_file_vectors]
provides:
  - SSH dispatch in IndexerService.run_source() via source.source_type == "ssh"
  - Deletion detection for all source types (stale File rows removed with Qdrant vector cleanup)
  - canonical_path parameter on _process_file() stores remote path in File.path not temp path
  - remote_mtime parameter on _needs_reindex() avoids stat() on temp SSH files
  - SSHSourceConnector.cleanup() called after run_source() completes
  - run_source() stats dict includes "deleted" key
affects: [backend/app/indexer/service.py, backend/tests/indexer/test_service.py]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - source_type dispatch pattern in run_source() — SSH vs local via source.source_type == "ssh"
    - Deletion detection via discovered_canonical set + notin_() query before processing loop
    - canonical_path parameter overrides str(file_path) for File.path and Qdrant payload
    - remote_mtime branch in _needs_reindex() — no stat() on temp files for SSH sources

key-files:
  created: []
  modified:
    - backend/app/indexer/service.py
    - backend/tests/indexer/test_service.py

key-decisions:
  - "Deletion detection runs before processing loop so stale rows are removed even when no new files arrive"
  - "discovered_canonical set distinguishes SSH (remote_canonical) vs local (str(path)) in single branch"
  - "stored_path = canonical_path or str(file_path) — backward compatible default for all existing callers"
  - "remote_mtime == 0.0 always triggers re-index — unknown mtime is safer to re-index"
  - "cleanup() guarded by hasattr — connector duck-typing, LocalSourceConnector has no cleanup"
  - "result['deleted'] added to stats dict after status.to_dict() call — non-breaking addition"

patterns-established:
  - "SSH vs local dispatch: if source.source_type == 'ssh' branch at top of run_source()"
  - "canonical_path parameter pattern for _process_file — remote path stored, temp path used for I/O"

requirements-completed:
  - SRCS-02

# Metrics
duration: 8min
completed: 2026-03-18
---

# Phase 16 Plan 02: SSH Service Integration Summary

**IndexerService wired for SSH dispatch with deletion detection and canonical remote path storage in File.path using source_type branching and RemoteFileInfo parameter threading.**

## Performance

- **Duration:** 8 min
- **Started:** 2026-03-18T00:00:00Z
- **Completed:** 2026-03-18T00:08:00Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments

- SSH source dispatch: `source.source_type == "ssh"` routes to `SSHSourceConnector` with `load_ssh_creds()`
- Deletion detection: stale `File` rows removed with Qdrant vector cleanup before processing loop, applies to both local and SSH sources
- Canonical path storage: `_process_file(canonical_path=...)` stores remote form (`hostname:/path`) in `File.path`, not temp path
- `_needs_reindex` extended with `remote_mtime` parameter to avoid `stat()` on temp SSH files
- `connector.cleanup()` called after commit via `hasattr` guard
- Full indexer test suite passes (43 tests, zero failures; 2 pre-existing failures in `test_router.py` and `test_vector_db_provider.py` unrelated to this plan)

## Task Commits

Each task was committed atomically:

1. **RED: Failing tests** - `439699d` (test)
2. **Task 1: SSH dispatch, deletion detection, canonical path** - `a3619e2` (feat)

**Plan metadata:** (docs commit — to be created)

_Note: TDD tasks have test commit then implementation commit._

## Files Created/Modified

- `backend/app/indexer/service.py` - SSH dispatch, deletion detection, canonical_path and remote_mtime parameters, cleanup() call, "deleted" stats key
- `backend/tests/indexer/test_service.py` - Added test_stale_file_removed, test_ssh_source_dispatch, test_ssh_canonical_path_stored

## Decisions Made

- Deletion detection runs before the processing loop so stale rows are purged even on a source with no new files
- `discovered_canonical` set uses different expressions for SSH vs local: `info.remote_canonical` vs `str(p)` — avoids any path normalization mismatch
- `stored_path = canonical_path or str(file_path)` — backward compatible for all existing `_process_file` callers
- `remote_mtime == 0.0` always triggers re-index — unknown mtime is safer to re-index than to skip
- `cleanup()` guarded by `hasattr` — duck-typing keeps `LocalSourceConnector` unchanged
- `result["deleted"] = deleted_count` added after `status.to_dict()` — non-breaking stats extension

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered

None. Pre-existing failures in `test_router.py::test_manual_trigger` (requires live Qdrant) and `test_vector_db_provider.py::test_memory_provider_upsert_and_search` (uses invalid non-UUID point ID "a") were confirmed pre-existing via git stash check and are out of scope.

## User Setup Required

None — no external service configuration required.

## Next Phase Readiness

- SSH source indexing is fully wired end-to-end: credentials → SSH discovery → canonical path → deletion detection → embedding
- Phase 16 Plan 03 (router/API wiring) can now wire the SSH source management endpoints
- SRCS-02 requirement complete

---
*Phase: 16-ssh-source-connector*
*Completed: 2026-03-18*
