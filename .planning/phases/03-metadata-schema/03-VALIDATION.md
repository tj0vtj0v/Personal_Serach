---
phase: 3
slug: metadata-schema
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-08
---

# Phase 3 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.0.2 (already in dev deps) |
| **Config file** | `backend/pyproject.toml` — `[tool.pytest.ini_options]` |
| **Quick run command** | `uv run --directory backend pytest tests/db/ -x -q` |
| **Full suite command** | `uv run --directory backend pytest -x -q` |
| **Estimated runtime** | ~10 seconds |

---

## Sampling Rate

- **After every task commit:** Run `uv run --directory backend pytest tests/db/ -x -q`
- **After every plan wave:** Run `uv run --directory backend pytest -x -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** ~10 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 3-01-01 | 01 | 0 | INFRA-03 | unit | `uv run --directory backend pytest tests/db/test_models.py::test_files_table_schema -x` | ❌ W0 | ⬜ pending |
| 3-01-02 | 01 | 0 | INFRA-03 | unit | `uv run --directory backend pytest tests/db/test_models.py::test_chunks_table_schema -x` | ❌ W0 | ⬜ pending |
| 3-01-03 | 01 | 0 | INFRA-03 | unit | `uv run --directory backend pytest tests/db/test_models.py::test_index_runs_table_schema -x` | ❌ W0 | ⬜ pending |
| 3-01-04 | 01 | 0 | INFRA-03 | unit | `uv run --directory backend pytest tests/db/test_models.py::test_cascade_delete -x` | ❌ W0 | ⬜ pending |
| 3-02-01 | 02 | 0 | INFRA-06 | unit | `uv run --directory backend pytest tests/db/test_version_check.py::test_mismatch_warning -x` | ❌ W0 | ⬜ pending |
| 3-02-02 | 02 | 0 | INFRA-06 | unit | `uv run --directory backend pytest tests/db/test_version_check.py::test_no_mismatch -x` | ❌ W0 | ⬜ pending |
| 3-02-03 | 02 | 0 | INFRA-06 | unit | `uv run --directory backend pytest tests/db/test_version_check.py::test_empty_db -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `backend/tests/db/__init__.py` — package marker
- [ ] `backend/tests/db/conftest.py` — shared `db_engine` and `db_session` fixtures (in-memory SQLite)
- [ ] `backend/tests/db/test_models.py` — stubs for INFRA-03 (schema, cascade delete)
- [ ] `backend/tests/db/test_version_check.py` — stubs for INFRA-06 (mismatch check logic)

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| `alembic upgrade head` runs without error on fresh DB | INFRA-03 | Alembic CLI output requires human inspection | Run `uv run --directory backend alembic upgrade head` and verify exit 0 + no errors |
| WARNING appears in backend logs when model mismatch on startup | INFRA-06 | Log output requires manual inspection | Start backend with mismatched `EMBEDDING_MODEL` env var; check container logs for WARNING |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 15s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
