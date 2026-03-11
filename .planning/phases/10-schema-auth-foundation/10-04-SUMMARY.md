---
phase: 10-schema-auth-foundation
plan: 04
subsystem: auth
tags: [sqlalchemy, fastapi, permissions, access-control, sqlite, pytest, tdd]

# Dependency graph
requires:
  - phase: 10-02
    provides: "User, Source, SourceGrant, UserGroup ORM models; get_current_user dependency"
provides:
  - "PermissionFilteredQuery Depends()-compatible class in backend/app/auth/permissions.py"
  - "Unified allowed_source_ids via direct grants, group grants, and public sources"
  - "Admin bypass: is_admin=True users see all sources without explicit grants"
  - "Full passing test suite for USER-01 (6 tests, no skips)"
affects:
  - "Phase 13 search endpoints (inject via Depends() for source-scoped filtering)"
  - "Any future endpoint requiring source-level access control"

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Dependency class pattern: __init__ takes Annotated[User, Depends(...)] and Annotated[Session, Depends(...)]"
    - "Cached property pattern: _cached: list[int] | None, computed once per request via _compute()"
    - "set-based accumulation for deduplication before returning list[int]"
    - "make_pfq bypass helper: object.__new__() to unit-test Depends() classes without FastAPI"

key-files:
  created:
    - backend/app/auth/permissions.py
  modified:
    - backend/tests/auth/test_permissions.py

key-decisions:
  - "Admin bypass implemented via is_admin check — admins see all source IDs without needing grants (simplifies admin tooling)"
  - "Set-based accumulation (set[int]) for deduplication — avoids DISTINCT SQL and handles cross-path overlap cleanly"
  - "PermissionFilteredQuery uses property caching (_cached) so allowed_source_ids can be called multiple times within a request at zero extra cost"
  - "make_pfq unit test helper uses object.__new__ to bypass FastAPI DI — keeps tests fast and independent of HTTP layer"

patterns-established:
  - "Permission bypass before grant queries: always check is_admin first to short-circuit DB queries for admin users"
  - "Source access = union of: is_public sources + direct user grants + group-delegated grants"

requirements-completed: [USER-01]

# Metrics
duration: 5min
completed: 2026-03-11
---

# Phase 10 Plan 04: PermissionFilteredQuery Summary

**FastAPI-injectable PermissionFilteredQuery class enforcing source-scoped access control (USER-01) via direct grants, group grants, public sources, and admin bypass — 6 tests all passing.**

## Performance

- **Duration:** ~5 min
- **Started:** 2026-03-11T07:22:00Z
- **Completed:** 2026-03-11T07:23:21Z
- **Tasks:** 1 (TDD: RED + GREEN)
- **Files modified:** 2

## Accomplishments
- Implemented `PermissionFilteredQuery` as a FastAPI `Depends()`-compatible class that computes `allowed_source_ids` for any authenticated user
- Access logic merges three orthogonal grant paths (public, direct, group-based) using set deduplication — no duplicates possible regardless of grant overlap
- Admin bypass short-circuits all grant queries for `is_admin=True` users, returning all source IDs
- Replaced 4 Wave 0 skip stubs with 6 full passing tests (added `test_no_duplicate_ids` and `test_admin_sees_all_sources` as plan specified)

## Task Commits

Each TDD phase was committed atomically:

1. **Task 1 RED: Failing permission tests** - `43f1655` (test)
2. **Task 1 GREEN: PermissionFilteredQuery implementation** - `93d8e42` (feat)

**Plan metadata:** (docs commit follows)

_Note: TDD tasks have two commits (test RED -> feat GREEN)_

## Files Created/Modified
- `backend/app/auth/permissions.py` - PermissionFilteredQuery class (created)
- `backend/tests/auth/test_permissions.py` - 6 full passing tests replacing Wave 0 skip stubs (modified)

## Decisions Made
- Admin bypass via `is_admin` check before any grant queries — simplifies admin tooling and eliminates need for admin-level grants
- Set-based accumulation (`set[int]`) for deduplication — avoids SQL `DISTINCT` and handles all overlap cases cleanly
- Property caching (`_cached: list[int] | None`) so `allowed_source_ids` is a zero-cost repeated call within one request
- `make_pfq` helper using `object.__new__()` to bypass FastAPI DI in unit tests — keeps tests fast and purely focused on query logic

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- `PermissionFilteredQuery` is ready for Phase 13 search endpoints to inject via `Depends()`
- Usage pattern: `pfq: Annotated[PermissionFilteredQuery, Depends()]` then `source_ids = pfq.allowed_source_ids`
- All 73 tests pass; no regressions introduced

---
*Phase: 10-schema-auth-foundation*
*Completed: 2026-03-11*
