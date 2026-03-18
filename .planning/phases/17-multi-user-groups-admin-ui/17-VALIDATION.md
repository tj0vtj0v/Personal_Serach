---
phase: 17
slug: multi-user-groups-admin-ui
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-18
---

# Phase 17 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x (backend) + Playwright/manual (frontend) |
| **Config file** | `backend/pytest.ini` or `backend/pyproject.toml` |
| **Quick run command** | `cd backend && python -m pytest tests/ -x -q` |
| **Full suite command** | `cd backend && python -m pytest tests/ -v` |
| **Estimated runtime** | ~30 seconds |

---

## Sampling Rate

- **After every task commit:** Run `cd backend && python -m pytest tests/ -x -q`
- **After every plan wave:** Run `cd backend && python -m pytest tests/ -v`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 17-01-01 | 01 | 1 | USER-02 | unit | `cd backend && python -m pytest tests/test_admin_grants.py -x -q` | ❌ W0 | ⬜ pending |
| 17-01-02 | 01 | 1 | USER-02 | unit | `cd backend && python -m pytest tests/test_admin_grants.py -x -q` | ❌ W0 | ⬜ pending |
| 17-02-01 | 02 | 2 | UI-07 | manual | N/A — browser verification | N/A | ⬜ pending |
| 17-02-02 | 02 | 2 | UI-07 | manual | N/A — browser verification | N/A | ⬜ pending |
| 17-02-03 | 02 | 2 | UI-07 | manual | N/A — browser verification | N/A | ⬜ pending |
| 17-03-01 | 03 | 2 | USER-03 | unit | `cd backend && python -m pytest tests/test_permissions.py -x -q` | ✅ | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `backend/tests/test_admin_grants.py` — stubs for GET /admin/sources/{id}/grants and DELETE /admin/sources/{id}/grants/{grant_id}

*Existing infrastructure covers permissions and search endpoint testing.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Admin page renders Users/Groups/Sources tabs | UI-07 | Browser UI — no automated E2E framework | Navigate to /admin, verify three sections visible |
| Source visibility toggle updates search results | USER-02 | Requires full stack running + search query | Toggle source to restricted, run search as non-admin, confirm source absent |
| Admin nav link hidden for non-admin users | UI-07 | Browser UI conditional rendering | Log in as non-admin, confirm /admin link not in nav |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
