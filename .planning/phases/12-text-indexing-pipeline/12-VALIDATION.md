---
phase: 12
slug: text-indexing-pipeline
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-12
---

# Phase 12 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.0.2 |
| **Config file** | `backend/pyproject.toml` (`[tool.pytest.ini_options]`) |
| **Quick run command** | `cd backend && python -m pytest tests/indexer/ -x -q` |
| **Full suite command** | `cd backend && python -m pytest tests/ -q` |
| **Estimated runtime** | ~30 seconds |

---

## Sampling Rate

- **After every task commit:** Run `cd backend && python -m pytest tests/indexer/ -x -q`
- **After every plan wave:** Run `cd backend && python -m pytest tests/ -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 12-W0-01 | 01 | 0 | INDX-01..06, SRCS-01, SRCS-03 | setup | `cd backend && python -m pytest tests/indexer/ -x -q` | ❌ W0 | ⬜ pending |
| 12-connector | TBD | 1 | SRCS-01, SRCS-03 | unit | `pytest tests/indexer/test_connector.py -x` | ❌ W0 | ⬜ pending |
| 12-service-pipeline | TBD | 1 | INDX-01, INDX-02 | integration | `pytest tests/indexer/test_service.py::test_full_pipeline tests/indexer/test_service.py::test_no_raw_content_in_db -x` | ❌ W0 | ⬜ pending |
| 12-service-incremental | TBD | 1 | INDX-05 | unit | `pytest tests/indexer/test_service.py::test_incremental_skip tests/indexer/test_service.py::test_clock_drift -x` | ❌ W0 | ⬜ pending |
| 12-scheduler | TBD | 1 | INDX-04 | unit | `pytest tests/indexer/test_scheduler.py -x` | ❌ W0 | ⬜ pending |
| 12-router-trigger | TBD | 2 | INDX-03 | integration | `pytest tests/indexer/test_router.py::test_manual_trigger -x` | ❌ W0 | ⬜ pending |
| 12-router-status | TBD | 2 | INDX-06 | integration | `pytest tests/indexer/test_router.py::test_status_endpoint -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `backend/tests/indexer/__init__.py` — package marker
- [ ] `backend/tests/indexer/conftest.py` — shared fixtures: `db_session`, mock `EmbeddingProvider`, mock `VectorDBProvider` (memory), sample `Source` record, sample `File` record, `tmp_path` file tree
- [ ] `backend/tests/indexer/test_service.py` — stubs for INDX-01, INDX-02, INDX-05 (test_full_pipeline, test_no_raw_content_in_db, test_incremental_skip, test_clock_drift)
- [ ] `backend/tests/indexer/test_connector.py` — stubs for SRCS-01, SRCS-03 (test_local_discover, test_hostname_stamped)
- [ ] `backend/tests/indexer/test_scheduler.py` — stubs for INDX-04
- [ ] `backend/tests/indexer/test_router.py` — stubs for INDX-03, INDX-06 (test_manual_trigger, test_status_endpoint)
- [ ] New packages: `uv add "apscheduler>=3.11,<4.0" "qdrant-client[fastembed]"` — apscheduler not yet in pyproject.toml; fastembed extra not yet activated

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Scheduler fires automatically at configured interval | INDX-04 | Real-time scheduler behavior requires wall-clock observation | Start app with `INDEX_INTERVAL_HOURS=0.001` (~3.6 sec); observe logs for automatic trigger firing without API call |
| Per-source progress visible in UI status endpoint | INDX-06 | UI display requires manual visual inspection | Trigger index run, then GET `/api/index/status`; verify per-source `last_run`, `file_count`, `error` fields present and accurate |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
