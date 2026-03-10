---
phase: 08-authentication
plan: 01
subsystem: auth
tags: [jwt, pyjwt, pwdlib, argon2, httponly-cookie, fastapi, python]

# Dependency graph
requires:
  - phase: 01-project-scaffolding
    provides: FastAPI app skeleton with routers and CORSMiddleware
  - phase: 07-web-ui-shell
    provides: Frontend SvelteKit shell that will consume auth endpoints
provides:
  - JWT httpOnly cookie login/logout for FastAPI backend (/api/auth/login, /api/auth/logout)
  - get_current_user FastAPI dependency (reads Cookie, validates JWT, returns sub)
  - AuthSettings (pydantic-settings) with jwt_secret_key, jwt_ttl_minutes, auth_username, auth_password_hash
  - All existing API routes (/api/health, /api/crawl) now require valid JWT cookie
affects:
  - 08-02-authentication (SvelteKit frontend auth that calls these endpoints)

# Tech tracking
tech-stack:
  added: [pyjwt==2.11.0, pwdlib==0.3.0 (with argon2-cffi backend)]
  patterns:
    - httpOnly cookie JWT auth (no Authorization header, no localStorage)
    - Router-level Depends(get_current_user) for blanket route protection
    - pydantic-settings AuthSettings singleton for all auth config
    - OAuth2PasswordRequestForm for form-encoded login endpoint
    - dependency_overrides in existing tests to bypass auth

key-files:
  created:
    - backend/app/auth/__init__.py
    - backend/app/auth/config.py
    - backend/app/auth/jwt.py
    - backend/app/auth/password.py
    - backend/app/auth/dependencies.py
    - backend/app/routers/auth.py
    - backend/tests/auth/__init__.py
    - backend/tests/auth/test_jwt.py
    - backend/tests/auth/test_password.py
    - backend/tests/auth/test_router.py
  modified:
    - backend/app/routers/health.py
    - backend/app/main.py
    - backend/tests/test_health.py
    - backend/pyproject.toml

key-decisions:
  - "PyJWT (import jwt) used for JWT encoding/decoding — not python-jose or passlib"
  - "pwdlib[argon2] for Argon2id password hashing — not bcrypt or passlib"
  - "httpOnly SameSite=lax cookie for token transport — not Authorization header or localStorage"
  - "Router-level Depends(get_current_user) applied to existing routers (health) — not per-endpoint"
  - "allow_credentials=True added to CORSMiddleware — required for browser to send cookies cross-origin"
  - "dependency_overrides used in existing test_health.py to bypass auth without rewriting test logic"

patterns-established:
  - "Auth bypass in tests: use app.dependency_overrides[get_current_user] = lambda: 'admin' pattern"
  - "Auth monkeypatching: patch app.auth.jwt.auth_settings and app.routers.auth.auth_settings separately"
  - "verify_password wraps pwdlib exceptions and returns False — never propagates"

requirements-completed: [AUTH-01]

# Metrics
duration: 2min
completed: 2026-03-10
---

# Phase 8 Plan 01: JWT Backend Authentication Summary

**Argon2id password auth with PyJWT httpOnly cookie sessions, protecting all existing FastAPI routes via router-level dependency injection**

## Performance

- **Duration:** 2 min
- **Started:** 2026-03-10T00:57:47Z
- **Completed:** 2026-03-10T01:00:00Z
- **Tasks:** 2 (RED + GREEN TDD cycle)
- **Files modified:** 13

## Accomplishments
- Full auth module: config (pydantic-settings), JWT (PyJWT HS256), password (pwdlib Argon2id), dependency (get_current_user Cookie reader)
- Login endpoint issues httpOnly SameSite=lax JWT cookie; logout deletes it
- Health router protected via router-level Depends(get_current_user); main.py wired with auth router and allow_credentials=True
- All 9 auth tests GREEN (2 jwt, 2 password, 5 router); full 46-test suite passes with no regressions

## Task Commits

Each task was committed atomically:

1. **Task 1: RED — Install deps, create auth module skeleton and failing test stubs** - `698a32e` (test)
2. **Task 2: GREEN — Implement auth module fully, protect routes, wire into main.py** - `3bf8ad1` (feat)

_Note: TDD tasks — RED commit first, GREEN commit after all tests pass_

## Files Created/Modified
- `backend/app/auth/config.py` - AuthSettings (pydantic-settings) with jwt_secret_key, jwt_ttl_minutes, auth_username, auth_password_hash
- `backend/app/auth/jwt.py` - create_access_token() and decode_access_token() using PyJWT HS256
- `backend/app/auth/password.py` - get_password_hash() and verify_password() via pwdlib Argon2id
- `backend/app/auth/dependencies.py` - get_current_user FastAPI dependency (reads Cookie, validates JWT)
- `backend/app/routers/auth.py` - POST /auth/login and POST /auth/logout endpoints
- `backend/app/routers/health.py` - Added router-level Depends(get_current_user)
- `backend/app/main.py` - Added auth router at /api, added allow_credentials=True to CORS
- `backend/tests/auth/test_jwt.py` - 2 JWT unit tests
- `backend/tests/auth/test_password.py` - 2 password unit tests
- `backend/tests/auth/test_router.py` - 5 router integration tests
- `backend/tests/test_health.py` - Updated to use dependency_overrides to bypass auth
- `backend/pyproject.toml` - Added pyjwt and pwdlib[argon2] dependencies

## Decisions Made
- PyJWT (import jwt) chosen over python-jose — lighter, actively maintained, no passlib coupling
- pwdlib[argon2] for Argon2id hashing — modern alternative to passlib, purpose-built for password hashing
- httpOnly + SameSite=lax cookie transport — prevents XSS token theft; lax allows top-level navigation
- Router-level Depends(get_current_user) on existing routers — single point of protection, no per-endpoint decoration needed
- allow_credentials=True added to CORSMiddleware — without this, browser rejects credentialed cookie requests
- dependency_overrides pattern adopted for test_health.py — avoids rewriting existing tests, clean isolation

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Updated test_health.py to bypass auth with dependency_overrides**
- **Found during:** Task 2 (GREEN — wiring auth into main.py)
- **Issue:** Pre-existing tests in tests/test_health.py called GET /api/health without auth cookies; adding router-level Depends(get_current_user) caused 2 tests to fail with 401
- **Fix:** Updated test_health.py to use FastAPI dependency_overrides pattern to inject a mock get_current_user returning "admin"
- **Files modified:** backend/tests/test_health.py
- **Verification:** Full suite: 46 passed, 0 failed
- **Committed in:** 3bf8ad1 (Task 2 GREEN commit)

---

**Total deviations:** 1 auto-fixed (Rule 1 - bug caused by current task's protected route change)
**Impact on plan:** Necessary correctness fix — pre-existing tests were incompatible with the auth gate added in Task 2. No scope creep.

## Issues Encountered
- None — implementation matched plan spec precisely. The 31-byte test-secret warning from PyJWT is expected in tests (test key is short by design); production key should be 32+ bytes.

## User Setup Required
To enable login in production, the following environment variables must be set in `.env`:
- `AUTH_PASSWORD_HASH` — output of `uv run python -c "from app.auth.password import get_password_hash; print(get_password_hash('your-password'))"`
- `JWT_SECRET_KEY` — a random 32+ byte string (e.g., `openssl rand -hex 32`)
- `AUTH_USERNAME` — defaults to `"admin"` if not set

## Next Phase Readiness
- Backend auth layer complete: login, logout, JWT cookie issuance, all routes protected
- Ready for Plan 08-02: SvelteKit frontend auth (login page, cookie management, auth state, route guards)
- No blockers — all 46 backend tests GREEN

---
*Phase: 08-authentication*
*Completed: 2026-03-10*
