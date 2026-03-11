---
phase: 10-schema-auth-foundation
plan: "03"
subsystem: api
tags: [fastapi, sqlalchemy, sqlite, admin, rbac, pydantic]

# Dependency graph
requires:
  - phase: 10-02
    provides: require_admin dependency, DB-backed auth, User/Group/Source/SourceGrant ORM models

provides:
  - FastAPI admin router with 11 endpoints for user, group, and source management
  - All /api/admin/* routes protected by require_admin (403 for non-admin, 401 for unauthenticated)
  - User CRUD: create with Argon2id-hashed password, list, deactivate/patch
  - Group management: create, add/remove members via UserGroup join table
  - Source management: register paths, assign access grants to users or groups
  - 11 passing tests covering all FOUND-03, FOUND-04, FOUND-05 behaviors

affects:
  - 10-04 (PermissionFilteredQuery will read source_grants created by these endpoints)
  - 13+ (all multi-user plans depend on admin endpoints for setup)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "_admin: Annotated[User, Depends(require_admin)] — auth-only dependency named _admin to signal it is not used in function body"
    - "StaticPool required for in-memory SQLite in TestClient fixtures — without it each connection gets a fresh empty DB"
    - "session.commit() + session.refresh(obj) after ORM inserts to populate auto-generated IDs before returning"
    - "datetime.utcnow() passed explicitly on ORM inserts (server_default only applies to raw SQL)"

key-files:
  created:
    - backend/app/routers/admin.py
  modified:
    - backend/app/main.py
    - backend/tests/admin/test_admin_router.py

key-decisions:
  - "StaticPool required in TestClient fixtures for in-memory SQLite — ensures all connections share same DB across request boundaries"
  - "_admin naming convention for auth-only Depends parameters (not used in function body)"
  - "Grant validation: exactly one of user_id or group_id required — 400 if neither or both provided"

patterns-established:
  - "Auth-only dependency: _admin: Annotated[User, Depends(require_admin)] on every admin route"
  - "TestClient fixture pattern: create StaticPool engine, seed data, override get_session, login to get cookie, yield (client, TestSession)"

requirements-completed:
  - FOUND-03
  - FOUND-04
  - FOUND-05

# Metrics
duration: 3min
completed: 2026-03-11
---

# Phase 10 Plan 03: Admin CRUD Router Summary

**FastAPI admin router with 11 endpoints for user/group/source management, all guarded by require_admin, with 11 passing TDD tests covering FOUND-03, FOUND-04, FOUND-05**

## Performance

- **Duration:** 3 min
- **Started:** 2026-03-11T07:17:19Z
- **Completed:** 2026-03-11T07:20:07Z
- **Tasks:** 1 (TDD: RED + GREEN)
- **Files modified:** 3

## Accomplishments

- Admin router with 11 endpoints: user CRUD (GET/POST users, PATCH users/{id}), group management (GET/POST groups, POST/DELETE groups/{id}/members), source management (GET/POST sources, PATCH sources/{id}, POST sources/{id}/grants)
- All routes protected by `require_admin` dependency — non-admin gets 403, unauthenticated gets 401
- Replaced all 11 `pytest.mark.skip` stubs with passing tests; full suite 67 passed 4 skipped

## Task Commits

Each task was committed atomically:

1. **Task 1 RED: Failing admin router tests** - `7553a09` (test)
2. **Task 1 GREEN: Admin router implementation** - `80df00e` (feat)

_TDD: RED commit (failing tests) followed by GREEN commit (implementation + StaticPool fix)_

## Files Created/Modified

- `backend/app/routers/admin.py` — Admin CRUD router with Pydantic request/response models and 11 endpoints
- `backend/app/main.py` — Added `from app.routers import admin` and `app.include_router(admin.router, prefix="/api")`
- `backend/tests/admin/test_admin_router.py` — Replaced 11 skip stubs with full test implementations using StaticPool fixture

## Decisions Made

- StaticPool required for in-memory SQLite in TestClient fixtures — without it each new SQLAlchemy connection gets a fresh empty DB (matches existing decision in STATE.md)
- `_admin` naming convention for auth-only Depends parameters signals it is injected for side-effects only and not used in the function body
- Grant validation requires exactly one of `user_id` or `group_id` — 400 returned if neither or both provided

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Added StaticPool to test fixture**
- **Found during:** Task 1 GREEN phase (first test run)
- **Issue:** Plan-specified fixture used `sessionmaker` without `StaticPool`, causing "no such table: users" error — each new SQLAlchemy connection opened a fresh in-memory DB, so the seeded tables were invisible to the test client
- **Fix:** Added `poolclass=StaticPool` from `sqlalchemy.pool` to the engine creation, matching the pattern already established in `tests/auth/test_router.py` and documented in STATE.md
- **Files modified:** `backend/tests/admin/test_admin_router.py`
- **Verification:** All 11 tests pass after fix
- **Committed in:** `80df00e` (Task 1 GREEN commit)

---

**Total deviations:** 1 auto-fixed (Rule 1 - Bug in plan-specified fixture)
**Impact on plan:** Required fix — the plan fixture was missing StaticPool which is a known project requirement documented in STATE.md. No scope creep.

## Issues Encountered

None beyond the StaticPool fix documented above.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- All admin management endpoints available: user creation/deactivation, group management, source registration and grant assignment
- Plans 10-04 (PermissionFilteredQuery) and 13+ (search, indexing) can now rely on these endpoints for test fixture setup
- No blockers

## Self-Check: PASSED

All created files confirmed on disk. All task commits verified in git history.

---
*Phase: 10-schema-auth-foundation*
*Completed: 2026-03-11*
