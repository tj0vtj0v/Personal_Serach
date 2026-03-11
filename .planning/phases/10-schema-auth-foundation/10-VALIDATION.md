---
phase: 10
slug: schema-auth-foundation
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-11
---

# Phase 10 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.0.2 |
| **Config file** | `backend/pyproject.toml` — `[tool.pytest.ini_options]` with `testpaths = ["tests"]` |
| **Quick run command** | `uv run --directory backend pytest tests/ -x -q` |
| **Full suite command** | `uv run --directory backend pytest tests/ -v` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run `uv run --directory backend pytest tests/ -x -q`
- **After every plan wave:** Run `uv run --directory backend pytest tests/ -v`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 15 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 10-01-01 | 01 | 1 | FOUND-01 | unit | `uv run --directory backend pytest tests/db/test_models.py -x` | ✅ extend existing | ⬜ pending |
| 10-01-02 | 01 | 1 | FOUND-01 | unit | `uv run --directory backend pytest tests/db/test_models.py::test_files_table_schema -x` | ✅ extend existing | ⬜ pending |
| 10-02-01 | 02 | 1 | FOUND-02 | unit | `uv run --directory backend pytest tests/auth/test_router.py::test_login_success -x` | ✅ update existing | ⬜ pending |
| 10-02-02 | 02 | 1 | FOUND-02 | unit | `uv run --directory backend pytest tests/auth/test_router.py::test_login_invalid -x` | ✅ update existing | ⬜ pending |
| 10-02-03 | 02 | 1 | FOUND-02 | unit | `uv run --directory backend pytest tests/auth/test_router.py::test_login_inactive_user -x` | ❌ Wave 0 | ⬜ pending |
| 10-03-01 | 03 | 2 | FOUND-03 | unit | `uv run --directory backend pytest tests/admin/test_admin_router.py::test_create_user -x` | ❌ Wave 0 | ⬜ pending |
| 10-03-02 | 03 | 2 | FOUND-03 | unit | `uv run --directory backend pytest tests/admin/test_admin_router.py::test_non_admin_forbidden -x` | ❌ Wave 0 | ⬜ pending |
| 10-03-03 | 03 | 2 | FOUND-03 | unit | `uv run --directory backend pytest tests/admin/test_admin_router.py::test_deactivate_user -x` | ❌ Wave 0 | ⬜ pending |
| 10-04-01 | 03 | 2 | FOUND-04 | unit | `uv run --directory backend pytest tests/admin/test_admin_router.py::test_create_group -x` | ❌ Wave 0 | ⬜ pending |
| 10-05-01 | 03 | 2 | FOUND-05 | unit | `uv run --directory backend pytest tests/admin/test_admin_router.py::test_register_source -x` | ❌ Wave 0 | ⬜ pending |
| 10-05-02 | 03 | 2 | FOUND-05 | unit | `uv run --directory backend pytest tests/admin/test_admin_router.py::test_assign_source_to_user -x` | ❌ Wave 0 | ⬜ pending |
| 10-06-01 | 04 | 2 | USER-01 | unit | `uv run --directory backend pytest tests/auth/test_permissions.py -x` | ❌ Wave 0 | ⬜ pending |
| 10-06-02 | 04 | 2 | USER-01 | unit | `uv run --directory backend pytest tests/auth/test_permissions.py::test_empty_grants -x` | ❌ Wave 0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/admin/__init__.py` — makes admin test directory a package
- [ ] `tests/admin/test_admin_router.py` — stubs for FOUND-03, FOUND-04, FOUND-05
- [ ] `tests/auth/test_permissions.py` — stubs for USER-01 (PermissionFilteredQuery)
- [ ] Update `tests/auth/test_router.py` — add `test_login_inactive_user`, update fixtures for DB-backed login

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Bootstrap admin user creation on fresh DB | FOUND-03 | Requires Docker container startup sequence | Run `docker compose up` on a clean volume; verify `uv run --directory backend python -m app.scripts.create_admin` creates admin successfully |
| Env-var auth no longer works after Phase 10 | FOUND-02 | Requires removing env vars from running container | After migration, unset `AUTH_USERNAME`/`AUTH_PASSWORD` env vars; confirm login still succeeds via DB credentials only |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 15s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
