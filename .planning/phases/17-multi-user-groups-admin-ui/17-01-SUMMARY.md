---
phase: 17-multi-user-groups-admin-ui
plan: 01
subsystem: api
tags: [fastapi, sqlalchemy, pydantic, pytest, admin, grants, sources]

# Dependency graph
requires:
  - phase: 10-schema-auth-foundation
    provides: SourceGrant model, require_admin Depends, admin router structure
  - phase: 16-ssh-source-connector
    provides: Source model with hostname/source_type, SSH credential endpoint pattern
provides:
  - GET /admin/sources/{source_id}/grants — list grants for a source
  - DELETE /admin/sources/{source_id}/grants/{grant_id} — revoke a specific grant
  - PATCH /admin/sources/{source_id} with JSON body (PatchSourceRequest) — toggle is_public
affects: [17-multi-user-groups-admin-ui frontend plans]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - PatchSourceRequest body model pattern — all PATCH endpoints now use Pydantic body (not query params)
    - list_grants uses select(SourceGrant).where(source_id == x) with scalars().all()
    - delete_grant validates source_id match on grant before deletion

key-files:
  created: []
  modified:
    - backend/app/routers/admin.py
    - backend/tests/admin/test_admin_router.py

key-decisions:
  - "PatchSourceRequest body model replaces is_public query param on patch_source — matches all other PATCH endpoints in the router"
  - "list_grants validates source existence (404) before querying grants — consistent with other endpoints"
  - "delete_grant checks grant.source_id == source_id to prevent cross-source grant deletion"

patterns-established:
  - "Grant list/delete pattern: validate source exists → query/delete SourceGrant → commit"

requirements-completed: [USER-02, USER-03]

# Metrics
duration: 4min
completed: 2026-03-18
---

# Phase 17 Plan 01: Grant Management Endpoints Summary

**GET /admin/sources/{id}/grants and DELETE grants/{grant_id} added; patch_source changed from query param to PatchSourceRequest JSON body for frontend compatibility**

## Performance

- **Duration:** 4 min
- **Started:** 2026-03-18T15:35:42Z
- **Completed:** 2026-03-18T15:39:50Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments
- Added `GET /admin/sources/{source_id}/grants` endpoint returning `list[GrantResponse]` with 404 guard on source
- Added `DELETE /admin/sources/{source_id}/grants/{grant_id}` endpoint returning 204, with source_id mismatch guard
- Fixed `patch_source` to accept `PatchSourceRequest` JSON body instead of a query param — required for frontend PATCH calls
- Added `PatchSourceRequest` Pydantic model (`is_public: bool | None = None`)
- Extended test suite with `test_list_grants`, `test_delete_grant`, `test_patch_source_is_public`; all 14 admin tests pass

## Task Commits

Each task was committed atomically:

1. **Task 1: Wave 0 — add skipped test stubs for grant endpoints** - `83e7fce` (test)
2. **Task 2: Implement grant list, grant delete, and fix patch_source body** - `a9a463c` (feat)

**Plan metadata:** (docs commit follows)

_Note: TDD tasks — RED stub commit then GREEN implementation commit_

## Files Created/Modified
- `backend/app/routers/admin.py` - Added PatchSourceRequest model, list_grants, delete_grant; fixed patch_source signature
- `backend/tests/admin/test_admin_router.py` - Added three new passing tests for grant list, delete, and patch body

## Decisions Made
- PatchSourceRequest body model replaces is_public query param — all PATCH endpoints in router now use Pydantic body for consistency and frontend compatibility
- list_grants validates source existence before querying grants (404 guard)
- delete_grant checks grant.source_id == source_id to prevent cross-source grant deletion

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
- Pre-existing `test_manual_trigger` failure in `tests/indexer/test_router.py` (Qdrant connection refused on localhost:6333) — unrelated to this plan's changes. Admin test suite `tests/admin/` is fully green (14 passed, 0 failed).

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- Grant management API complete — frontend can now list and revoke grants and toggle source visibility via JSON body PATCH
- All three endpoints enforce admin auth via `require_admin` Depends (non-admin returns 403)
- Ready for Phase 17 frontend plans that consume these endpoints

## Self-Check: PASSED

- FOUND: backend/app/routers/admin.py (list_grants and delete_grant endpoints present at line 359+)
- FOUND: backend/tests/admin/test_admin_router.py (test_list_grants, test_delete_grant, test_patch_source_is_public)
- FOUND: .planning/phases/17-multi-user-groups-admin-ui/17-01-SUMMARY.md
- FOUND: commit 83e7fce (TDD RED stubs)
- FOUND: commit a9a463c (feat implementation)

---
*Phase: 17-multi-user-groups-admin-ui*
*Completed: 2026-03-18*
