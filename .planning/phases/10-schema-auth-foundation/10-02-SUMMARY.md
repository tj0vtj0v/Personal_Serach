---
phase: 10-schema-auth-foundation
plan: "02"
subsystem: auth
tags: [argon2id, pwdlib, sqlalchemy, fastapi, jwt, sqlite, pytest, staticpool]

# Dependency graph
requires:
  - phase: 10-01
    provides: User ORM model in backend/app/db/models.py with hashed_password, is_active, is_admin fields

provides:
  - DB-backed login endpoint (POST /api/auth/login) using Argon2id via pwdlib
  - get_current_user dependency returning User ORM object with is_active enforcement
  - require_admin dependency raising 403 for non-admin users
  - Bootstrap admin CLI script (app/scripts/create_admin.py) to seed first admin from env vars

affects:
  - 10-03
  - 10-04
  - 13-search-api
  - all phases requiring admin endpoints

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "FastAPI dependency_overrides + StaticPool for SQLite in-memory test isolation across async threads"
    - "Bootstrap CLI script pattern using sys.exit(1) guard against non-empty table"
    - "require_admin as a composed dependency wrapping get_current_user"

key-files:
  created:
    - backend/app/scripts/__init__.py
    - backend/app/scripts/create_admin.py
  modified:
    - backend/app/auth/config.py
    - backend/app/auth/dependencies.py
    - backend/app/routers/auth.py
    - backend/tests/auth/test_router.py

key-decisions:
  - "SQLite :memory: test DB requires StaticPool — without it each new connection in the async test thread gets a fresh empty DB (no tables, no data)"
  - "Test fixture uses with TestClient(app) context manager to trigger lifespan — required for proper test isolation"
  - "AUTH_USERNAME and AUTH_PASSWORD removed from .env and AuthSettings — pydantic-settings rejects extra fields by default"
  - "Bootstrap script uses sys.exit(1) if users table is non-empty to prevent accidental admin overwrites"

patterns-established:
  - "StaticPool pattern: use sqlalchemy.pool.StaticPool for all in-memory SQLite test fixtures in this project"
  - "Session override pattern: dependency_overrides[get_session] = override_get_session where override_get_session is a generator yielding from TestSession()"

requirements-completed:
  - FOUND-02

# Metrics
duration: 6min
completed: 2026-03-11
---

# Phase 10 Plan 02: DB-Backed Auth and Bootstrap CLI Summary

**Env-var plaintext login replaced with Argon2id DB-backed auth; get_current_user returns User ORM; require_admin added; bootstrap CLI seeds first admin from env vars**

## Performance

- **Duration:** 6 min
- **Started:** 2026-03-11T07:08:47Z
- **Completed:** 2026-03-11T07:15:31Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments

- POST /api/auth/login now queries the users table, verifies Argon2id password hash, and checks is_active before issuing JWT cookie
- get_current_user returns a full User ORM object (not a bare string) and raises 401 for inactive users even with a valid token
- require_admin dependency chains off get_current_user and raises 403 for non-admin users — ready for admin endpoints in 10-03/10-04
- Bootstrap CLI script at app/scripts/create_admin.py seeds the first admin user from ADMIN_USERNAME/ADMIN_PASSWORD env vars with a non-empty guard

## Task Commits

Each task was committed atomically:

1. **Task 1: DB-backed login and upgraded get_current_user** - `ce8c06f` (feat)
2. **Task 2: Bootstrap admin CLI script** - `8b0ca3c` (feat)

## Files Created/Modified

- `backend/app/auth/config.py` - Removed auth_username/auth_password fields; only jwt_secret_key and jwt_ttl_minutes remain
- `backend/app/auth/dependencies.py` - get_current_user returns User ORM with is_active check; require_admin added
- `backend/app/routers/auth.py` - Login uses DB lookup + verify_password instead of env-var comparison
- `backend/tests/auth/test_router.py` - Rewritten with in-memory SQLite fixture using StaticPool; test_login_inactive_user added
- `backend/app/scripts/__init__.py` - Empty package init (created)
- `backend/app/scripts/create_admin.py` - Bootstrap CLI: seeds first admin from env vars with guard against non-empty users table

## Decisions Made

- Used `StaticPool` from sqlalchemy.pool for all test DB engines — without it, SQLite `:memory:` creates a fresh database per connection, so the async FastAPI request thread sees empty tables even though setup seeded data in a different connection.
- Used `with TestClient(app)` as context manager (not bare `TestClient(app)`) — ensures the app lifespan runs and dependency overrides are in scope during requests.
- Removed `AUTH_USERNAME` and `AUTH_PASSWORD` from `backend/.env` — pydantic-settings v2 with `extra="ignore"` not set will reject unknown fields, causing ValidationError on startup.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed SQLite in-memory cross-thread isolation via StaticPool**
- **Found during:** Task 1 (TDD GREEN phase — test_login_success)
- **Issue:** `create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})` gives each connection a separate empty database. The FastAPI request handler runs in an async thread; `dependency_overrides` routes to the test sessionmaker, but that session creates a new connection which gets a NEW empty in-memory DB — "no such table: users".
- **Fix:** Added `poolclass=StaticPool` to the test engine; this forces all connections through one physical SQLite connection, so all sessions see the same in-memory database.
- **Files modified:** `backend/tests/auth/test_router.py`
- **Verification:** All 6 auth router tests pass including test_login_inactive_user; full suite 56 passed 14 skipped
- **Committed in:** `ce8c06f` (Task 1 commit)

**2. [Rule 1 - Bug] Removed stale AUTH_USERNAME/AUTH_PASSWORD from .env**
- **Found during:** Task 1 (first test run after config.py change)
- **Issue:** `backend/.env` still had `AUTH_USERNAME=admin` and `AUTH_PASSWORD=admin`. After removing those fields from AuthSettings, pydantic-settings raised `ValidationError: 2 validation errors for AuthSettings — extra inputs are not permitted`.
- **Fix:** Replaced `.env` contents with a comment explaining the removal.
- **Files modified:** `backend/.env` (gitignored — not committed)
- **Verification:** `uv run --directory backend pytest tests/auth/test_jwt.py` passes; no ValidationError on import
- **Committed in:** Not committed (file is gitignored)

---

**Total deviations:** 2 auto-fixed (2 Rule 1 bugs)
**Impact on plan:** Both fixes were necessary for the test infrastructure to work correctly. No scope creep; all planned functionality delivered as specified.

## Issues Encountered

The SQLite StaticPool requirement is a non-obvious gotcha when using FastAPI TestClient with `dependency_overrides` and async routing. The symptom ("no such table") looks like a migration problem but is actually a connection identity problem. The fix is always `StaticPool` for in-memory SQLite test fixtures in async FastAPI applications.

## User Setup Required

To seed the first admin user after deployment:

```bash
ADMIN_USERNAME=admin ADMIN_PASSWORD=<secure-password> \
  uv run --directory backend python -m app.scripts.create_admin
```

Run this once on a fresh database. If users already exist, the script exits 1 with a warning.

## Next Phase Readiness

- DB-backed auth is complete — 10-03 (admin user management endpoints) and 10-04 (source/grant management) can use `require_admin` as their authentication gate immediately.
- `get_current_user` returns a full `User` ORM object with `.id`, `.is_admin`, `.groups`, `.source_grants` — the search permission filter in Phase 13 can use this directly.
- No blockers.

---
*Phase: 10-schema-auth-foundation*
*Completed: 2026-03-11*
