---
phase: 2
slug: docker-foundation
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-07
---

# Phase 2 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.x (backend unit tests); shell smoke checks for Docker layer |
| **Config file** | `backend/pyproject.toml` (`[tool.pytest.ini_options]`) |
| **Quick run command** | `uv run --directory backend pytest tests/ -x -q` |
| **Full suite command** | `uv run --directory backend pytest tests/` + Docker smoke checklist |
| **Estimated runtime** | ~30 seconds (unit tests); ~60 seconds (Docker smoke checks) |

---

## Sampling Rate

- **After every task commit:** Run `uv run --directory backend pytest tests/ -x -q`
- **After every plan wave:** Run `docker compose up -d && docker compose ps` (verify all containers healthy)
- **Before `/gsd:verify-work`:** Full suite must be green (all 8 smoke checks pass)
- **Max feedback latency:** 60 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 02-01-01 | 01 | 1 | INFRA-02 | smoke | `docker compose up -d && docker compose ps` (all 4 running) | ❌ W0 | ⬜ pending |
| 02-01-02 | 01 | 1 | INFRA-02 | smoke | `docker compose exec backend wget -qO- http://qdrant:6333/healthz` | ❌ W0 | ⬜ pending |
| 02-01-03 | 01 | 1 | INFRA-02 | smoke | `docker compose ps backend` shows `(healthy)` | ❌ W0 | ⬜ pending |
| 02-01-04 | 01 | 1 | INFRA-02 | smoke | `docker compose ps qdrant` shows `(healthy)` | ❌ W0 | ⬜ pending |
| 02-01-05 | 01 | 1 | INFRA-02 | smoke | `docker compose ps ollama` shows `(healthy)` | ❌ W0 | ⬜ pending |
| 02-01-06 | 01 | 1 | INFRA-02 | smoke | `docker compose exec frontend wget -qO- http://localhost:3000` returns HTML | ❌ W0 | ⬜ pending |
| 02-02-01 | 02 | 2 | INFRA-02 | smoke | `docker compose -f compose.yml -f compose.4070ti.yml exec ollama nvidia-smi` | ❌ W0 | ⬜ pending |
| 02-02-02 | 02 | 2 | INFRA-02 | manual | Change `COMPOSE_FILE` in `.env`, verify `docker compose ps` shows correct images | manual-only | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `scripts/smoke-test.sh` — Docker smoke test script covering all INFRA-02 container checks
- [ ] `.env.example` — documents `COMPOSE_FILE` options for each hardware target
- [ ] Verify `backend/tests/test_health.py` exists from Phase 1 (health endpoint unit test)

*If none: "Existing infrastructure covers all phase requirements."*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Target switch works (single config change) | INFRA-02 | Requires human verification of which containers start per target | Change `COMPOSE_FILE` in `.env` to each target override, run `docker compose ps`, confirm correct images and GPU config |
| GPU passthrough actually works on Jetson Xavier | INFRA-02 | Requires physical Jetson hardware | SSH into Jetson, run `docker compose -f compose.yml -f compose.jetson.yml exec ollama nvidia-smi` |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 60s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
