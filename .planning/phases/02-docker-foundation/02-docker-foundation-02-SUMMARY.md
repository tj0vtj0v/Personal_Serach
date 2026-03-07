---
phase: 02-docker-foundation
plan: 02
subsystem: infra
tags: [docker, compose, nvidia, gpu, rtx-4070ti, jetson-xavier, multi-target]

# Dependency graph
requires:
  - phase: 02-docker-foundation plan 01
    provides: compose.yml base stack with four services and no GPU blocks
provides:
  - GPU passthrough override (compose.4070ti.yml) for RTX 4070 Ti via deploy.resources.reservations.devices
  - Jetson Xavier override (compose.jetson.yml) via runtime: nvidia + dustynv/ollama image
  - Active .env file with CPU-only default and one-line target switching
affects: [03-indexing-pipeline, 04-search-api, any phase deploying to GPU targets]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Docker Compose overlay/override pattern for hardware-specific GPU configuration
    - COMPOSE_FILE env var for runtime target selection without editing base files
    - Separate GPU passthrough mechanisms: deploy.resources (desktop/WSL2) vs runtime: nvidia (Jetson)

key-files:
  created:
    - compose.4070ti.yml
    - compose.jetson.yml
    - .env
  modified: []

key-decisions:
  - "RTX 4070 Ti uses deploy.resources.reservations.devices with capabilities: [gpu] — the standard Docker GPU passthrough mechanism"
  - "Jetson Xavier uses runtime: nvidia (host library mount) — incompatible with deploy.resources approach on JetPack"
  - "dustynv/ollama:latest required for Jetson (not ollama/ollama — ARM64/JetPack incompatible)"
  - "count: all used exclusively — count and device_ids are mutually exclusive in Docker Compose"
  - ".env defaults to COMPOSE_FILE=compose.yml (CPU-only) so stack works on any machine by default"

patterns-established:
  - "Override pattern: base compose.yml has no GPU config; hardware-specific overlays add only what changes"
  - "Target switching: change COMPOSE_FILE value in .env — no base file edits needed"

requirements-completed: [INFRA-02]

# Metrics
duration: 1min
completed: 2026-03-07
---

# Phase 2 Plan 02: GPU Override Files Summary

**Multi-target GPU passthrough via Docker Compose overlays: compose.4070ti.yml (deploy.resources) and compose.jetson.yml (runtime: nvidia + dustynv/ollama), with one-line .env target switching**

## Performance

- **Duration:** ~1 min
- **Started:** 2026-03-07T22:48:13Z
- **Completed:** 2026-03-07T22:48:56Z
- **Tasks:** 1 of 2 complete (Task 2 awaiting human verification)
- **Files modified:** 3

## Accomplishments

- Created compose.4070ti.yml with deploy.resources.reservations.devices GPU blocks on backend and ollama (capabilities: [gpu] required field present)
- Created compose.jetson.yml with runtime: nvidia on both services and dustynv/ollama:latest image for Jetson JetPack compatibility
- Created .env defaulting to CPU-only target; .env confirmed gitignored in .gitignore
- Both override files validated with `docker compose config --quiet` — no parse errors

## Task Commits

Each task was committed atomically:

1. **Task 1: GPU override files and .env target setup** - `5b2ee93` (feat)

**Plan metadata:** pending final commit after human verification

## Files Created/Modified

- `compose.4070ti.yml` - RTX 4070 Ti GPU passthrough via deploy.resources.reservations.devices on backend and ollama
- `compose.jetson.yml` - Jetson Xavier GPU passthrough via runtime: nvidia + dustynv/ollama:latest image
- `.env` - Active target config (gitignored); defaults to COMPOSE_FILE=compose.yml (CPU-only)

## Decisions Made

- RTX 4070 Ti uses the standard Docker GPU passthrough (`deploy.resources.reservations.devices`) — works on WSL2 with NVIDIA Container Toolkit installed on Windows host
- Jetson Xavier uses `runtime: nvidia` (host library mount mechanism) — this is the JetPack-compatible approach, not `deploy.resources`
- `dustynv/ollama:latest` required for Jetson — the standard `ollama/ollama` image does not support ARM64 JetPack
- `count: all` used exclusively — `count` and `device_ids` are mutually exclusive in Docker Compose; mixing them causes a deployment error
- `capabilities: [gpu]` is REQUIRED in the devices block — omitting it causes a compose deployment error
- `.env` defaults to CPU-only so the stack works on any machine without GPU hardware

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

**Task 2 awaiting human verification.** Run from repo root (D:/Git/PersonalSearch):

1. `docker compose up -d --build` — start all four containers (CPU-only)
2. `docker compose ps` — confirm all four services healthy within ~60s
3. `bash scripts/smoke-test.sh` — all checks should PASS, exits 0
4. Network connectivity: `docker compose exec backend python -c "import urllib.request; print(urllib.request.urlopen('http://qdrant:6333/healthz').read())"`
5. Teardown: `docker compose down` — verify volumes persist with `docker volume ls | grep personalsearch`

Type "approved" when smoke tests pass to complete this plan.

## Next Phase Readiness

After human verification approval:
- Full Docker stack confirmed working end-to-end (CPU target)
- GPU override files ready for testing on target hardware
- Phase 2 complete — ready for Phase 3: Indexing Pipeline

---
*Phase: 02-docker-foundation*
*Completed: 2026-03-07*
