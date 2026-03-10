---
phase: 09-deployment-configs
plan: "01"
subsystem: deployment
tags: [docker, healthchecks, resource-limits, gpu, compose]
dependency_graph:
  requires: []
  provides:
    - HTTP healthchecks for Qdrant and Ollama in compose.yml
    - Memory limits for all four services in compose.4070ti.yml and compose.jetson.yml
    - Public health endpoint confirmed by tests without dependency_overrides
  affects:
    - Docker Compose service readiness detection
    - Container memory safety on GPU deployment targets
tech_stack:
  added: []
  patterns:
    - "bash /dev/tcp printf GET for HTTP healthchecks inside containers without curl/wget"
    - "deploy.resources.limits + reservations in single block to coexist with GPU devices"
key_files:
  created: []
  modified:
    - backend/tests/test_health.py
    - compose.yml
    - compose.4070ti.yml
    - compose.jetson.yml
decisions:
  - "Ollama start_period increased to 60s (from 30s) and retries to 5 — cold-start can take 30-90s; start_period failures do not count against retries"
  - "compose.4070ti.yml limits+reservations merged in single deploy.resources block — two separate deploy keys would be invalid Compose schema"
  - "Jetson limits added as limits-only blocks (no GPU devices key) — Jetson uses runtime: nvidia, not deploy.resources.devices"
  - "test_health.py rewrites removed dependency_overrides entirely — health.py has no auth dependency, overrides were masking the true public status"
metrics:
  duration: 5min
  completed_date: "2026-03-10"
  tasks_completed: 3
  files_modified: 4
---

# Phase 9 Plan 1: Healthchecks and Resource Limits Summary

**One-liner:** HTTP healthchecks via bash /dev/tcp printf for Qdrant and Ollama, memory limits in both GPU overlay files, public health endpoint confirmed with tests that skip dependency_overrides entirely.

## What Was Built

Three targeted changes to the deployment configuration:

1. **HTTP healthchecks (compose.yml):** Replaced bare TCP probes (`</dev/tcp/...`) for Qdrant and Ollama with HTTP GET requests via `printf ... > /dev/tcp`. Qdrant now checks `/healthz`, Ollama checks `/`. Ollama `start_period` raised from 30s to 60s, retries to 5.

2. **Resource limits (compose.4070ti.yml):** All four services now have `memory` limits. Backend (2G) and Ollama (8G) carry their existing GPU `reservations.devices` in the same `deploy.resources` block. Qdrant (2G) and Frontend (512M) have limits-only blocks.

3. **Resource limits (compose.jetson.yml):** All four services have `memory` limits added. Ollama (8G), Backend (2G), Qdrant (2G), Frontend (512M). No GPU devices block — Jetson uses `runtime: nvidia`.

4. **Public health test (backend/tests/test_health.py):** Replaced two tests that used `dependency_overrides[get_current_user]` with three tests that call `/api/health` directly. Confirmed the endpoint is genuinely public (no auth dependency in health.py).

## Verification

- Full pytest suite: 48/48 passed
- `docker compose config --quiet`: exit 0
- `docker compose -f compose.yml -f compose.4070ti.yml config --quiet`: exit 0
- `docker compose -f compose.yml -f compose.jetson.yml config --quiet`: exit 0

## Commits

| Task | Commit | Description |
|------|--------|-------------|
| 1 | d0635e0 | test(09-01): confirm /api/health is public — no dependency_overrides needed |
| 2 | 2026fd2 | feat(09-01): upgrade qdrant and ollama healthchecks to HTTP endpoint checks |
| 3 | f28dc20 | feat(09-01): add memory limits to GPU overlay files |

## Deviations from Plan

None — plan executed exactly as written.

## Self-Check: PASSED

- [x] backend/tests/test_health.py exists and has 3 tests passing
- [x] compose.yml contains `printf.*GET /healthz` (Qdrant HTTP check)
- [x] compose.yml contains `printf.*GET / HTTP` (Ollama HTTP check)
- [x] compose.4070ti.yml contains `memory: 8G` (Ollama) and `memory: 2G` (backend)
- [x] compose.jetson.yml contains `memory: 8G` (Ollama)
- [x] All commits d0635e0, 2026fd2, f28dc20 exist in git log
