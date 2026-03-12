---
phase: 13
slug: text-search-query-pipeline-frontend-wiring
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-12
---

# Phase 13 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x (backend) + vitest (frontend) |
| **Config file** | `backend/pyproject.toml` / `frontend/vite.config.ts` |
| **Quick run command** | `cd backend && python -m pytest tests/ -x -q --tb=short` |
| **Full suite command** | `cd backend && python -m pytest tests/ -q && cd ../frontend && npx vitest run` |
| **Estimated runtime** | ~45 seconds |

---

## Sampling Rate

- **After every task commit:** Run `cd backend && python -m pytest tests/ -x -q --tb=short`
- **After every plan wave:** Run `cd backend && python -m pytest tests/ -q && cd ../frontend && npx vitest run`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 45 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 13-01-01 | 01 | 1 | QURY-01 | unit | `cd backend && python -m pytest tests/query/test_service.py -x -q` | ❌ W0 | ⬜ pending |
| 13-01-02 | 01 | 1 | QURY-01 | unit | `cd backend && python -m pytest tests/query/test_service.py -x -q` | ❌ W0 | ⬜ pending |
| 13-01-03 | 01 | 1 | QURY-01 | unit | `cd backend && python -m pytest tests/query/test_service.py -x -q` | ❌ W0 | ⬜ pending |
| 13-02-01 | 02 | 1 | QURY-02 | unit | `cd backend && python -m pytest tests/query/test_context.py -x -q` | ❌ W0 | ⬜ pending |
| 13-02-02 | 02 | 1 | QURY-02 | unit | `cd backend && python -m pytest tests/query/test_context.py -x -q` | ❌ W0 | ⬜ pending |
| 13-03-01 | 03 | 1 | QURY-03 | unit | `cd backend && python -m pytest tests/query/test_router.py -x -q` | ❌ W0 | ⬜ pending |
| 13-03-02 | 03 | 1 | QURY-04 | unit | `cd backend && python -m pytest tests/query/test_router.py -x -q` | ❌ W0 | ⬜ pending |
| 13-04-01 | 04 | 2 | UI-01 | unit | `cd frontend && npx vitest run src/tests/SearchPage.test.ts` | ❌ W0 | ⬜ pending |
| 13-04-02 | 04 | 2 | UI-02 | unit | `cd frontend && npx vitest run src/tests/SearchPage.test.ts` | ❌ W0 | ⬜ pending |
| 13-05-01 | 05 | 2 | UI-03 | unit | `cd frontend && npx vitest run src/tests/FilterPanel.test.ts` | ❌ W0 | ⬜ pending |
| 13-05-02 | 05 | 2 | UI-04 | unit | `cd frontend && npx vitest run src/tests/FilterPanel.test.ts` | ❌ W0 | ⬜ pending |
| 13-06-01 | 06 | 2 | UI-05 | unit | `cd frontend && npx vitest run src/tests/ProgressDisplay.test.ts` | ❌ W0 | ⬜ pending |
| 13-07-00 | 07 | 4 | UI-04 | unit | `cd backend && python -m pytest tests/admin/test_admin_router.py -x -q --tb=short` | ✅ exists | ⬜ pending |
| 13-07-01 | 07 | 4 | UI-04, UI-05 | unit | `cd frontend && npx vitest run src/tests/DirectoryManager.test.ts` | ❌ W0 | ⬜ pending |
| 13-07-02 | 07 | 4 | UI-01 | compile | `cd frontend && npx tsc --noEmit` | N/A | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `backend/tests/query/test_service.py` — stubs for QURY-01
- [ ] `backend/tests/query/test_context.py` — stubs for QURY-02
- [ ] `backend/tests/query/test_router.py` — stubs for QURY-03, QURY-04
- [ ] `backend/tests/query/conftest.py` — shared fixtures (mock Qdrant, mock Ollama, mock ExtractorDispatcher)
- [ ] `frontend/src/tests/DirectoryManager.test.ts` — skipped stubs for UI-04, UI-05 (Plan 13-01 creates these; Plan 13-07 makes them pass)

Note: Plans 13-04, 13-05, 13-06 each create their own test files during execution (not Wave 0 stubs). Set `wave_0_complete: true` after Plan 13-01 executes.

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Answer panel streams LLM response token-by-token | UI-02 | SSE streaming requires browser | Submit query, verify tokens appear progressively |
| Filter panel populates from real indexed sources | UI-03 | Requires live Qdrant data | Open filter panel, verify sources match indexed paths |
| Directory manager shows live indexing progress bar | UI-05 | Real-time polling requires browser | Trigger index, watch status update every 2s |
| Source path add/remove persists to DB | UI-04 | UI state + persistence across reload | Add path, reload page, verify still listed; remove, reload, verify gone |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 45s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
