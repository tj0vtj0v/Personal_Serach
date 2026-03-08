---
phase: 6
slug: file-crawling
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-08
---

# Phase 6 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.0.x |
| **Config file** | `backend/pyproject.toml` (`[tool.pytest.ini_options]`) |
| **Quick run command** | `uv run --directory backend pytest tests/crawl/ -x -q` |
| **Full suite command** | `uv run --directory backend pytest -x -q` |
| **Estimated runtime** | ~10 seconds |

---

## Sampling Rate

- **After every task commit:** Run `uv run --directory backend pytest tests/crawl/ -x -q`
- **After every plan wave:** Run `uv run --directory backend pytest -x -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** ~10 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 6-01-01 | 01 | 0 | CRAWL-01 | unit | `uv run --directory backend pytest tests/crawl/test_config.py -x -q` | ❌ Wave 0 | ⬜ pending |
| 6-01-02 | 01 | 0 | CRAWL-01, CRAWL-02 | unit | `uv run --directory backend pytest tests/crawl/test_scanner.py -x -q` | ❌ Wave 0 | ⬜ pending |
| 6-01-03 | 01 | 0 | CRAWL-03, CRAWL-04 | unit | `uv run --directory backend pytest tests/crawl/test_service.py -x -q` | ❌ Wave 0 | ⬜ pending |
| 6-02-01 | 02 | 1 | CRAWL-01 | unit | `uv run --directory backend pytest tests/crawl/test_config.py -x -q` | ❌ Wave 0 | ⬜ pending |
| 6-02-02 | 02 | 1 | CRAWL-01, CRAWL-02 | unit | `uv run --directory backend pytest tests/crawl/test_scanner.py::test_multi_root tests/crawl/test_scanner.py::test_exclusions tests/crawl/test_scanner.py::test_file_exclusions -x -q` | ❌ Wave 0 | ⬜ pending |
| 6-02-03 | 02 | 2 | CRAWL-03 | unit | `uv run --directory backend pytest tests/crawl/test_service.py::test_unchanged_skipped tests/crawl/test_service.py::test_modified_file -x -q` | ❌ Wave 0 | ⬜ pending |
| 6-02-04 | 02 | 2 | CRAWL-04 | unit | `uv run --directory backend pytest tests/crawl/test_service.py::test_deleted_file tests/crawl/test_service.py::test_cascade_delete -x -q` | ❌ Wave 0 | ⬜ pending |
| 6-02-05 | 02 | 2 | All | unit | `uv run --directory backend pytest tests/crawl/test_service.py::test_index_run_stats tests/crawl/test_service.py::test_index_run_failure -x -q` | ❌ Wave 0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `backend/tests/crawl/__init__.py` — package marker
- [ ] `backend/tests/crawl/conftest.py` — `tmp_path`-based test trees, in-memory DB session (reuse pattern from `tests/db/conftest.py`)
- [ ] `backend/tests/crawl/test_config.py` — stubs for CRAWL-01 config loading
- [ ] `backend/tests/crawl/test_scanner.py` — stubs for CRAWL-01, CRAWL-02
- [ ] `backend/tests/crawl/test_service.py` — stubs for CRAWL-03, CRAWL-04, IndexRun
- [ ] `backend/app/crawl/__init__.py` — package marker

*Framework install: `pytest>=9.0.2` already present in dev dependencies.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Permission-denied paths are logged and skipped without aborting crawl | CRAWL-01 | Requires OS-level permission manipulation to test reliably | Create a directory, remove read permissions, run crawl, verify warning logged and crawl completes with `errors > 0` in stats |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 10s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
