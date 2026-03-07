---
phase: 1
slug: project-scaffolding
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-07
---

# Phase 1 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest |
| **Config file** | `backend/pyproject.toml` (`[tool.pytest.ini_options]`) — Wave 0 installs |
| **Quick run command** | `uv run --directory backend pytest tests/test_health.py -x` |
| **Full suite command** | `uv run --directory backend pytest tests/ -v` |
| **Estimated runtime** | ~5 seconds |

---

## Sampling Rate

- **After every task commit:** Run `uv run --directory backend pytest tests/test_health.py -x`
- **After every plan wave:** Run `uv run --directory backend pytest tests/ -v`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 10 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 1-??-?? | 01 | 0 | INFRA-01 | unit | `uv run --directory backend pytest tests/test_health.py -x` | ❌ W0 | ⬜ pending |
| 1-??-?? | 01 | 1 | INFRA-01 | unit | `uv run --directory backend pytest tests/test_health.py::test_health_check -x` | ❌ W0 | ⬜ pending |
| 1-??-?? | 01 | 1 | INFRA-01 | smoke (manual) | `npm run dev:frontend` then open browser | manual only | ⬜ pending |
| 1-??-?? | 01 | 1 | INFRA-01 | smoke | `test -d backend && test -d frontend && echo OK` | inline | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `backend/tests/__init__.py` — makes tests a proper package
- [ ] `backend/tests/test_health.py` — health check test covering INFRA-01
- [ ] `backend/pyproject.toml` pytest config block — `[tool.pytest.ini_options]` with `testpaths = ["tests"]`
- [ ] `uv add --dev pytest` — install pytest as dev dependency

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| SvelteKit frontend renders in browser | INFRA-01 | Browser rendering cannot be automated without Playwright at this phase | Run `npm run dev:frontend`, open browser, verify blank page loads with no console errors |
| Clone-to-running in under 5 minutes | INFRA-01 | Requires fresh environment and timing | Follow README from scratch in a temp directory, measure time to first running service |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 10s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
