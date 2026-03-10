---
phase: 9
slug: deployment-configs
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-10
---

# Phase 9 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest (already installed, backend/tests/) |
| **Config file** | backend/pyproject.toml (`[tool.pytest.ini_options]`) |
| **Quick run command** | `uv run --directory backend pytest backend/tests/test_health.py -x` |
| **Full suite command** | `uv run --directory backend pytest backend/tests/ -x` |
| **Estimated runtime** | ~5 seconds |

---

## Sampling Rate

- **After every task commit:** Run `uv run --directory backend pytest backend/tests/test_health.py -x`
- **After every plan wave:** Run `uv run --directory backend pytest backend/tests/ -x`
- **Before `/gsd:verify-work`:** Full suite must be green + `docker compose config --quiet` validates all three targets
- **Max feedback latency:** ~5 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 9-01-01 | 01 | 1 | DEPLOY-03 | unit | `uv run --directory backend pytest backend/tests/test_health.py -x` | ✅ | ⬜ pending |
| 9-01-02 | 01 | 1 | DEPLOY-03 | unit | `uv run --directory backend pytest backend/tests/test_health.py -x` | ✅ | ⬜ pending |
| 9-01-03 | 01 | 1 | DEPLOY-01 | smoke | `docker compose -f compose.yml -f compose.4070ti.yml config --quiet` | ✅ | ⬜ pending |
| 9-01-04 | 01 | 1 | DEPLOY-01 | smoke | `docker compose -f compose.yml -f compose.jetson.yml config --quiet` | ✅ | ⬜ pending |
| 9-02-01 | 02 | 2 | DEPLOY-01 | smoke | `docker compose -f compose.yml -f compose.vps.yml config --quiet` | ❌ W0 | ⬜ pending |
| 9-02-02 | 02 | 2 | DEPLOY-01 | integration/human | `bash scripts/smoke-test.sh` | ✅ | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

None — existing test infrastructure covers all automated phase requirements. The `compose.vps.yml` file will be created in plan execution.

*If none: "Existing infrastructure covers all phase requirements."*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| All services healthy after `docker compose up --wait` on 4070Ti target | DEPLOY-01 | Requires running Docker daemon with GPU | Run `bash scripts/deploy.sh 4070ti` and confirm "All services healthy." output |
| All services healthy after `docker compose up --wait` on VPS target | DEPLOY-01 | Requires running Docker daemon | Run `bash scripts/deploy.sh vps` and confirm "All services healthy." output |
| Ollama healthcheck passes after start_period on cold start | DEPLOY-03 | Requires actual container startup | Run `docker compose up -d ollama && docker compose ps ollama` after 60s |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 10s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
