---
phase: 10-schema-auth-foundation
verified: 2026-03-11T08:00:00Z
status: passed
score: 18/18 must-haves verified
re_verification: false
---

# Phase 10: Schema & Auth Foundation Verification Report

**Phase Goal:** Lay the DB schema and auth plumbing that all later multi-user features require.
**Verified:** 2026-03-11
**Status:** PASSED
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| #  | Truth | Status | Evidence |
|----|-------|--------|----------|
| 1  | Alembic migration 0002 creates users, groups, user_groups, sources, source_grants tables and adds source_id column to files | VERIFIED | `0002_schema_auth_foundation.py` has `down_revision = "0001"`, all 5 tables defined with correct columns and CASCADE FKs; `batch_alter_table` adds `source_id` to files |
| 2  | SQLAlchemy ORM models User, Group, UserGroup, Source, SourceGrant are importable from app.db.models and registered with Base.metadata | VERIFIED | All 5 classes present in `backend/app/db/models.py` using SQLAlchemy 2.0 Mapped style; File model has `source_id` FK and `source` relationship |
| 3  | test_models.py asserts each new table has the correct columns | VERIFIED | 8 new schema tests in `tests/db/test_models.py` — tables users, groups, user_groups, sources, source_grants, files.source_id, plus 2 cascade tests; all 39 phase-10 tests pass |
| 4  | All Wave 0 test stubs exist so subsequent plans have runnable test targets | VERIFIED | `tests/admin/test_admin_router.py` and `tests/auth/test_permissions.py` exist; stubs were replaced with full passing tests in Plans 03 and 04 |
| 5  | A user with a hashed Argon2id password in the users table can log in via POST /api/auth/login and receives a JWT cookie | VERIFIED | `auth.py` queries `User` by username, calls `verify_password()`, sets `access_token` cookie; `test_login_success` passes |
| 6  | Login for an inactive user (is_active=False) returns 401 | VERIFIED | `auth.py` login checks `not user.is_active`; `test_login_inactive_user` asserts 401 |
| 7  | The old env-var auth (auth_username/auth_password) is removed | VERIFIED | `config.py` has only `jwt_secret_key` and `jwt_ttl_minutes`; no `auth_username`/`auth_password` fields |
| 8  | get_current_user returns a User ORM object and raises 401 for inactive users even with a valid token | VERIFIED | `dependencies.py` returns `User` from `select(User).where(...)`, checks `not user.is_active` before returning |
| 9  | A bootstrap admin CLI script exists to create the first admin user from ADMIN_USERNAME / ADMIN_PASSWORD env vars when users table is empty | VERIFIED | `backend/app/scripts/create_admin.py` exists; checks for non-empty table, exits 1 if users exist, exits 2 if `ADMIN_PASSWORD` not set |
| 10 | An admin can POST /api/admin/users to create a new user account with a hashed password | VERIFIED | `admin.py` `create_user` endpoint with `require_admin`; `test_create_user` passes (201 + UserResponse) |
| 11 | PATCH /api/admin/users/{id} deactivates a user and their next login returns 401 | VERIFIED | `patch_user` endpoint sets `is_active`; `test_deactivate_user` confirms 401 on subsequent login |
| 12 | A non-admin authenticated user gets 403 on any /api/admin/* endpoint | VERIFIED | All admin routes use `_admin: Annotated[User, Depends(require_admin)]`; `test_non_admin_forbidden` asserts 403 |
| 13 | An admin can POST /api/admin/groups, add/remove members | VERIFIED | `create_group`, `add_member`, `remove_member` endpoints; `test_create_group`, `test_add_user_to_group`, `test_remove_user_from_group` all pass |
| 14 | An admin can POST /api/admin/sources to register source paths and assign grants | VERIFIED | `create_source` and `create_grant` endpoints; `test_register_source`, `test_assign_source_to_user`, `test_assign_source_to_group` all pass |
| 15 | PermissionFilteredQuery.allowed_source_ids returns correct source IDs for direct grants | VERIFIED | `permissions.py` queries `SourceGrant.user_id == user.id`; `test_allowed_source_ids_direct_grant` passes |
| 16 | PermissionFilteredQuery.allowed_source_ids includes source IDs via group membership | VERIFIED | `permissions.py` joins `UserGroup` then `SourceGrant.group_id.in_(group_ids)`; `test_allowed_source_ids_via_group` passes |
| 17 | A user with no grants gets empty list; sources with is_public=True appear for any user | VERIFIED | `test_empty_grants` (returns `[]`) and `test_public_source_visible_to_all` (returns public source.id) both pass |
| 18 | PermissionFilteredQuery is a FastAPI-injectable Depends()-compatible class | VERIFIED | `__init__` takes `Annotated[User, Depends(get_current_user)]` and `Annotated[Session, Depends(get_session)]`; admin bypass via `is_admin` tested in `test_admin_sees_all_sources` |

**Score:** 18/18 truths verified

---

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `backend/alembic/versions/0002_schema_auth_foundation.py` | Migration creating new tables and files.source_id | VERIFIED | `down_revision = "0001"`, 5 tables, batch_alter_table for files.source_id, full downgrade |
| `backend/app/db/models.py` | User, Group, UserGroup, Source, SourceGrant ORM models | VERIFIED | All 5 classes present; File model has source_id FK and source relationship |
| `backend/app/auth/dependencies.py` | get_current_user returning User ORM, require_admin | VERIFIED | `get_current_user -> User` with is_active check; `require_admin` raises 403 |
| `backend/app/auth/permissions.py` | PermissionFilteredQuery dependency class | VERIFIED | Full class with `allowed_source_ids` property, caching, direct/group/public/admin logic |
| `backend/app/routers/auth.py` | DB-backed login endpoint | VERIFIED | `select(User).where(...)` + `verify_password` + cookie set; no env-var comparison |
| `backend/app/routers/admin.py` | Admin CRUD router for users, groups, sources | VERIFIED | 11 endpoints with `Depends(require_admin)` on every route; `router` exported |
| `backend/app/main.py` | admin router registered at /api/admin prefix | VERIFIED | `app.include_router(admin.router, prefix="/api")` on line 49 |
| `backend/app/scripts/create_admin.py` | Bootstrap CLI creating first admin from env vars | VERIFIED | Non-empty guard, ADMIN_PASSWORD required, creates User with is_admin=True |
| `backend/app/auth/config.py` | AuthSettings without auth_username/auth_password | VERIFIED | Only `jwt_secret_key` and `jwt_ttl_minutes` fields |
| `backend/tests/db/test_models.py` | 8 new schema assertion tests | VERIFIED | test_users, test_groups, test_user_groups, test_sources, test_source_grants, test_files_source_id, test_user_cascade, test_source_grant_cascade |
| `backend/tests/admin/test_admin_router.py` | 11 passing tests for FOUND-03, FOUND-04, FOUND-05 | VERIFIED | Full implementations (no skip markers); 11 tests pass |
| `backend/tests/auth/test_router.py` | Auth router tests including test_login_inactive_user | VERIFIED | 6 tests pass; StaticPool fixture; no MockSettings patching |
| `backend/tests/auth/test_permissions.py` | 6 passing tests for USER-01 | VERIFIED | Full implementations (no skip markers); 6 tests pass |
| `backend/tests/admin/__init__.py` | Package init for admin test directory | VERIFIED | File exists |
| `backend/app/scripts/__init__.py` | Package init for scripts | VERIFIED | File exists |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `0002_schema_auth_foundation.py` | `models.py` | `__tablename__` must match migration table names | VERIFIED | `__tablename__ = "users"`, `"groups"`, `"user_groups"`, `"sources"`, `"source_grants"` all match migration `create_table` calls exactly |
| `tests/db/conftest.py` | `models.py` | `Base.metadata.create_all` picks up all models | VERIFIED | All models in single `models.py`; `from app.db.models import Base` in conftest picks them all up |
| `auth.py` router | `models.py User` | `session.execute(select(User).where(...))` | VERIFIED | Line 23: `select(User).where(User.username == form_data.username)` |
| `dependencies.py` | `models.py User` | `get_current_user` returns User ORM | VERIFIED | `-> User` return type, line 28: `select(User).where(User.username == username)` |
| `admin.py` | `dependencies.py` | `Depends(require_admin)` on every admin route | VERIFIED | Every endpoint parameter list has `_admin: Annotated[User, Depends(require_admin)]` |
| `admin.py` | `models.py` | ORM inserts for User, Group, UserGroup, Source, SourceGrant | VERIFIED | `session.add(User(...))`, `session.add(Group(...))`, `session.add(UserGroup(...))`, `session.add(Source(...))`, `session.add(SourceGrant(...))` all present |
| `permissions.py` | `models.py` | queries SourceGrant and UserGroup for allowed source IDs | VERIFIED | `select(SourceGrant.source_id).where(...)` and `select(UserGroup.group_id).where(...)` present |
| `permissions.py` | `dependencies.py` | injects get_current_user via Depends() | VERIFIED | `user: Annotated[User, Depends(get_current_user)]` in `__init__` |

---

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| FOUND-01 | 10-01 | Admin can create DB schema migration adding new tables | SATISFIED | `0002_schema_auth_foundation.py` exists with users, groups, user_groups, sources, source_grants tables and files.source_id; 8 schema assertion tests pass |
| FOUND-02 | 10-02 | User can log in with DB-backed Argon2id credentials | SATISFIED | `auth.py` login queries users table + `verify_password`; `test_login_success`, `test_login_invalid`, `test_login_inactive_user` all pass |
| FOUND-03 | 10-03 | Admin can create, edit, and deactivate user accounts via API | SATISFIED | GET/POST `/api/admin/users`, PATCH `/api/admin/users/{id}`; `test_create_user`, `test_list_users`, `test_deactivate_user`, `test_non_admin_forbidden` pass |
| FOUND-04 | 10-03 | Admin can create groups and assign users to groups via API | SATISFIED | POST `/api/admin/groups`, POST/DELETE `/api/admin/groups/{id}/members`; `test_create_group`, `test_add_user_to_group`, `test_remove_user_from_group` pass |
| FOUND-05 | 10-03 | Admin can register source paths and assign them to users or groups | SATISFIED | POST `/api/admin/sources`, POST `/api/admin/sources/{id}/grants`; `test_register_source`, `test_assign_source_to_user`, `test_assign_source_to_group` pass |
| USER-01 | 10-04 | Search results filtered so each user only sees accessible files | SATISFIED | `PermissionFilteredQuery.allowed_source_ids` merges direct grants + group grants + public sources; 6 unit tests all pass; class is Depends()-injectable for Phase 13 search endpoints |

All 6 requirements satisfied. No orphaned requirements.

---

### Anti-Patterns Found

None. Scanned all 7 modified/created source files for TODO, FIXME, XXX, HACK, PLACEHOLDER, return null, empty implementations — clean.

Deprecation warnings noted (not blockers):
- `datetime.utcnow()` is deprecated in Python 3.12+. Used in `admin.py` (3 locations), `tests/auth/test_router.py`, `tests/admin/test_admin_router.py`, `tests/auth/test_permissions.py`. These are warnings only — the code functions correctly. Severity: ℹ️ Info (no functional impact; a future cleanup pass should replace with `datetime.now(datetime.UTC)`).
- `InsecureKeyLengthWarning` for test JWT secret `"test-secret"` (11 bytes < 32 byte minimum). Test-only; production uses `jwt_secret_key` from `.env`. Severity: ℹ️ Info (test isolation concern, not a production issue).

---

### Human Verification Required

None. All phase-10 behaviors are fully verifiable programmatically via the test suite. The full suite of 73 tests passes with 0 failures.

---

### Test Suite Results

```
39 phase-10 tests: 39 passed, 0 failed
Full suite: 73 passed, 0 failed, 0 skipped
```

Test breakdown:
- `tests/db/test_models.py`: 12 tests pass (4 original + 8 new schema assertions)
- `tests/auth/test_router.py`: 6 tests pass (DB-backed auth, inactive user)
- `tests/auth/test_permissions.py`: 6 tests pass (direct grants, group grants, public sources, admin bypass, no duplicates, empty)
- `tests/admin/test_admin_router.py`: 11 tests pass (user CRUD, group management, source registration, grant assignment)

---

### Commit Verification

All 8 task commits from summaries verified in git history:

| Commit | Description | Plan |
|--------|-------------|------|
| `9a98ea8` | feat(10-01): add schema auth foundation migration and ORM models | 10-01 Task 1 |
| `039f6a9` | feat(10-01): add Wave 0 test stubs for admin router and permissions | 10-01 Task 2 |
| `ce8c06f` | feat(10-02): replace env-var login with DB-backed Argon2id auth | 10-02 Task 1 |
| `8b0ca3c` | feat(10-02): add bootstrap admin CLI script (create_admin.py) | 10-02 Task 2 |
| `7553a09` | test(10-03): add failing tests for admin router (RED) | 10-03 Task 1 RED |
| `80df00e` | feat(10-03): implement admin CRUD router (GREEN) | 10-03 Task 1 GREEN |
| `43f1655` | test(10-04): add failing permission filter tests (RED) | 10-04 Task 1 RED |
| `93d8e42` | feat(10-04): implement PermissionFilteredQuery dependency class | 10-04 Task 1 GREEN |

---

### Summary

Phase 10 fully achieves its goal: the DB schema and auth plumbing required for all later multi-user features are in place.

- The Alembic migration chain `0001 -> 0002` is intact and correctly creates all 5 new tables with cascade foreign keys.
- The ORM models are substantive, correctly wired, and all registered with `Base.metadata`.
- The auth stack is completely replaced: env-var plaintext comparison is gone; Argon2id DB-backed login is live; `get_current_user` returns a full `User` ORM object; `require_admin` enforces admin gating.
- Admin CRUD endpoints cover all three resource types (users, groups, sources) with correct 401/403 enforcement.
- `PermissionFilteredQuery` is a complete, tested, Depends()-injectable class ready for Phase 13 search endpoints to inject.
- All 6 requirement IDs (FOUND-01 through FOUND-05, USER-01) are fully satisfied with passing automated tests.

---

_Verified: 2026-03-11_
_Verifier: Claude (gsd-verifier)_
