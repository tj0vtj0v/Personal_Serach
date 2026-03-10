---
phase: 8
slug: authentication
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-10
---

# Phase 8 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.0+ (backend), vitest 4.x (frontend) |
| **Config file** | `backend/pyproject.toml` [tool.pytest.ini_options], `frontend/vite.config.ts` |
| **Quick run command** | `cd backend && uv run pytest tests/auth/ -x` |
| **Full suite command** | `cd backend && uv run pytest` / `cd frontend && npx vitest run` |
| **Estimated runtime** | ~15 seconds |

---

## Sampling Rate

- **After every task commit:** Run `uv run pytest tests/auth/ -x` (backend) or `npx vitest run src/tests/auth/` (frontend)
- **After every plan wave:** Run `cd backend && uv run pytest && cd ../frontend && npx vitest run`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** ~15 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 8-01-01 | 01 | 0 | AUTH-01 | unit | `uv run pytest tests/auth/test_jwt.py -x` | ❌ W0 | ⬜ pending |
| 8-01-02 | 01 | 0 | AUTH-01 | unit | `uv run pytest tests/auth/test_password.py -x` | ❌ W0 | ⬜ pending |
| 8-01-03 | 01 | 0 | AUTH-01 | unit | `uv run pytest tests/auth/test_router.py::test_login_success -x` | ❌ W0 | ⬜ pending |
| 8-01-04 | 01 | 0 | AUTH-01 | unit | `uv run pytest tests/auth/test_router.py::test_login_invalid -x` | ❌ W0 | ⬜ pending |
| 8-01-05 | 01 | 0 | AUTH-01 | unit | `uv run pytest tests/auth/test_router.py::test_protected_without_token -x` | ❌ W0 | ⬜ pending |
| 8-01-06 | 01 | 0 | AUTH-01 | unit | `uv run pytest tests/auth/test_router.py::test_protected_with_token -x` | ❌ W0 | ⬜ pending |
| 8-02-01 | 02 | 0 | AUTH-02 | unit | `npx vitest run src/tests/auth/LoginPage.test.ts` | ❌ W0 | ⬜ pending |
| 8-02-02 | 02 | 0 | AUTH-02 | unit | `uv run pytest tests/auth/test_router.py::test_logout_clears_cookie -x` | ❌ W0 | ⬜ pending |
| 8-02-03 | 02 | 1 | AUTH-02 | manual | N/A — real browser required | N/A | ⬜ pending |
| 8-02-04 | 02 | 1 | AUTH-02 | manual | N/A — real browser required | N/A | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `backend/tests/auth/__init__.py` — auth test package
- [ ] `backend/tests/auth/test_jwt.py` — stubs for AUTH-01 (JWT creation/verification)
- [ ] `backend/tests/auth/test_password.py` — stubs for AUTH-01 (password hashing/verification)
- [ ] `backend/tests/auth/test_router.py` — stubs for AUTH-01 endpoints + AUTH-02 logout
- [ ] `frontend/src/tests/auth/LoginPage.test.ts` — stubs for AUTH-02 login form rendering
- [ ] `backend/app/auth/__init__.py` — auth module package (required for imports in tests)

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Unauthenticated navigation redirected to /login | AUTH-02 | Requires real browser + httpOnly cookie round-trip; vitest/happy-dom cannot simulate full cookie forwarding through SvelteKit proxy | 1. Start backend + frontend. 2. Open browser in incognito. 3. Navigate to `/`. 4. Verify redirect to `/login`. |
| Session persists after browser refresh | AUTH-02 | Requires real browser session state; automated tests cannot verify cookie persistence across page loads | 1. Log in. 2. Refresh page. 3. Verify still on `/` (not redirected to `/login`). |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 15s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
