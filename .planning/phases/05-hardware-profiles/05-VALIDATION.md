---
phase: 5
slug: hardware-profiles
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-08
---

# Phase 5 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest ≥9.0.2 |
| **Config file** | `backend/pyproject.toml` → `[tool.pytest.ini_options]` |
| **Quick run command** | `uv run --directory backend pytest tests/test_hardware.py -x` |
| **Full suite command** | `uv run --directory backend pytest` |
| **Estimated runtime** | ~10 seconds |

---

## Sampling Rate

- **After every task commit:** Run `uv run --directory backend pytest tests/test_hardware.py -x`
- **After every plan wave:** Run `uv run --directory backend pytest`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 15 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 05-01-01 | 01 | 0 | INFRA-05 | unit | `uv run --directory backend pytest tests/test_hardware.py -x` | ❌ W0 | ⬜ pending |
| 05-01-02 | 01 | 1 | INFRA-05 | unit | `uv run --directory backend pytest tests/test_hardware.py::test_large_tier -x` | ❌ W0 | ⬜ pending |
| 05-01-03 | 01 | 1 | INFRA-05 | unit | `uv run --directory backend pytest tests/test_hardware.py::test_medium_tier -x` | ❌ W0 | ⬜ pending |
| 05-01-04 | 01 | 1 | INFRA-05 | unit | `uv run --directory backend pytest tests/test_hardware.py::test_cpu_only_no_gpu -x` | ❌ W0 | ⬜ pending |
| 05-01-05 | 01 | 1 | INFRA-05 | unit | `uv run --directory backend pytest tests/test_hardware.py::test_nvml_failure_falls_back -x` | ❌ W0 | ⬜ pending |
| 05-01-06 | 01 | 1 | INFRA-05 | unit | `uv run --directory backend pytest tests/test_hardware.py::test_cpu_cores_detected -x` | ❌ W0 | ⬜ pending |
| 05-02-01 | 02 | 1 | DEPLOY-02 | unit | `uv run --directory backend pytest tests/test_hardware.py::test_large_tier_sets_env_defaults -x` | ❌ W0 | ⬜ pending |
| 05-02-02 | 02 | 1 | DEPLOY-02 | unit | `uv run --directory backend pytest tests/test_hardware.py::test_hardware_profile_env_override -x` | ❌ W0 | ⬜ pending |
| 05-02-03 | 02 | 1 | DEPLOY-02 | unit | `uv run --directory backend pytest tests/test_hardware.py::test_direct_model_override_not_clobbered -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `backend/tests/test_hardware.py` — stubs for all INFRA-05 and DEPLOY-02 tests
- [ ] `uv add --directory backend nvidia-ml-py psutil` — new dependencies

*No new conftest.py needed — existing `tests/__init__.py` is sufficient; monkeypatch fixture is built-in.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| One-line startup log appears in Docker logs | INFRA-05 | Requires live container startup | `docker compose up backend 2>&1 \| grep Hardware` |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 15s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
