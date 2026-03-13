---
phase: 15
slug: face-pipeline
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-13
---

# Phase 15 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x |
| **Config file** | backend/pytest.ini (or pyproject.toml) |
| **Quick run command** | `cd backend && python -m pytest tests/indexer/test_face_pipeline.py tests/indexer/test_cluster_service.py tests/query/test_face_service.py tests/query/test_face_router.py -x -q` |
| **Full suite command** | `cd backend && python -m pytest tests/ -x -q` |
| **Estimated runtime** | ~30 seconds |

---

## Sampling Rate

- **After every task commit:** Run `cd backend && python -m pytest tests/indexer/test_face_pipeline.py tests/indexer/test_cluster_service.py tests/query/test_face_service.py tests/query/test_face_router.py -x -q`
- **After every plan wave:** Run `cd backend && python -m pytest tests/ -x -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 15-01-01 | 01 | 0 | EXTR-08 | unit stub | `pytest tests/indexer/test_face_pipeline.py -x -q` | ❌ W0 | ⬜ pending |
| 15-01-02 | 01 | 0 | FACE-01 | unit stub | `pytest tests/indexer/test_face_pipeline.py -x -q` | ❌ W0 | ⬜ pending |
| 15-01-03 | 01 | 0 | FACE-02 | unit stub | `pytest tests/indexer/test_cluster_service.py -x -q` | ❌ W0 | ⬜ pending |
| 15-01-04 | 01 | 0 | FACE-03 | unit stub | `pytest tests/query/test_face_service.py -x -q` | ❌ W0 | ⬜ pending |
| 15-01-05 | 01 | 0 | FACE-04 | unit stub | `pytest tests/indexer/test_face_pipeline.py -x -q` | ❌ W0 | ⬜ pending |
| 15-01-06 | 01 | 0 | QURY-07 | unit stub | `pytest tests/query/test_face_service.py -x -q` | ❌ W0 | ⬜ pending |
| 15-01-07 | 01 | 0 | QURY-08 | unit stub | `pytest tests/query/test_face_service.py -x -q` | ❌ W0 | ⬜ pending |
| 15-01-08 | 01 | 0 | UI-06 | manual | N/A — UI tagging page | ✅ | ⬜ pending |

---

## Wave 0 Requirements

- [ ] `backend/tests/indexer/test_face_pipeline.py` — stubs for EXTR-08, FACE-01, FACE-04 (detection, embedding extraction, name persistence)
- [ ] `backend/tests/indexer/test_cluster_service.py` — stubs for FACE-02 (HDBSCAN clustering, incremental assignment)
- [ ] `backend/tests/query/test_face_service.py` — stubs for FACE-03, QURY-07, QURY-08 (name search, photo upload search)
- [ ] `backend/tests/query/test_face_router.py` — stubs for FACE-02, QURY-07, QURY-08 (router endpoint coverage)
- [ ] `backend/tests/conftest.py` — shared fixtures if not already present

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Face tagging page renders clusters and allows name assignment | UI-06 | Browser UI interaction required | Open /faces page, verify clusters visible, assign a name, confirm it persists after page reload |
| Per-detection confirm/reject buttons function | UI-06 | Browser UI interaction required | Expand a cluster, click Confirm on a detection — verify green overlay appears; click Reject — verify red overlay |
| Face photo upload search returns matching images | QURY-08 | File upload + search result visual review | Upload a face photo via UI, verify matching images are returned in results |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
