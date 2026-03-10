---
phase: 09-deployment-configs
plan: 02
subsystem: infra
tags: [docker, docker-compose, deployment, bash, vps, resource-limits]

# Dependency graph
requires:
  - phase: 09-01
    provides: HTTP healthchecks and resource limits for 4070ti/jetson overlays
provides:
  - compose.vps.yml with CPU + memory limits for VPS CPU-only target
  - scripts/deploy.sh single-command launcher for all three hardware targets
  - .env.example updated with VPS overlay and AUTH_PASSWORD documentation
affects: []

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "export COMPOSE_FILE pattern for target selection in deploy.sh"
    - "deploy.sh defaults to vps target when no arg provided"

key-files:
  created:
    - compose.vps.yml
    - scripts/deploy.sh
  modified:
    - .env.example

key-decisions:
  - "deploy.sh defaults to vps (not bare compose.yml) so first-run on a VPS gets resource limits automatically"
  - "VPS overlay cpus 2.0 for ollama prevents backend starvation on 2-4 vCPU hosts"

patterns-established:
  - "Overlay pattern: compose.yml + compose.{target}.yml for all hardware targets"
  - "deploy.sh exports COMPOSE_FILE before docker compose up — no .env file modification required"

requirements-completed: [DEPLOY-01]

# Metrics
duration: 5min
completed: 2026-03-10
---

# Phase 9 Plan 2: Deployment Configs Summary

**VPS compose overlay with CPU/memory limits and single-command bash launcher for 4070ti, jetson, and vps hardware targets**

## Performance

- **Duration:** 5 min
- **Started:** 2026-03-10T10:45:00Z
- **Completed:** 2026-03-10T10:50:00Z
- **Tasks:** 2 of 3 automated (Task 3 is human-verify checkpoint)
- **Files modified:** 3

## Accomplishments

- compose.vps.yml: CPU + memory limits for all four services on VPS/CPU-only target (ollama 4G/2cpu, backend 1G/1cpu, qdrant 1G, frontend 256M)
- scripts/deploy.sh: single-command launcher accepting 4070ti|jetson|vps arg, defaults to vps, exits 1 with usage for unknown targets
- .env.example: VPS overlay option and AUTH_PASSWORD fully documented

## Task Commits

Each task was committed atomically:

1. **Task 1: Create compose.vps.yml and update .env.example** - `b010cb4` (feat)
2. **Task 2: Create scripts/deploy.sh single-command launcher** - `edc0187` (feat)
3. **Task 3: Human verify — all deployment targets healthy** - awaiting human verification

**Plan metadata:** (pending after checkpoint)

## Files Created/Modified

- `compose.vps.yml` - Resource limits overlay for VPS CPU-only deployment (cpus + memory for all 4 services)
- `scripts/deploy.sh` - Bash launcher: selects COMPOSE_FILE per target, calls docker compose up -d --build --wait
- `.env.example` - Added compose.vps.yml option and AUTH_USERNAME/AUTH_PASSWORD documentation

## Decisions Made

- deploy.sh defaults to vps (not bare compose.yml) so running without args on a VPS automatically applies resource limits
- VPS cpus limit for ollama set to 2.0 to prevent Ollama consuming all CPUs and starving backend on shared hosts

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- All compose config calls validate (base + 4070ti + jetson + vps overlays all exit 0)
- Full pytest suite: 48 tests passing
- deploy.sh argument handling verified: unknown targets exit 1 with usage message
- Awaiting human verification: docker compose up on an available target confirms all services healthy

---
*Phase: 09-deployment-configs*
*Completed: 2026-03-10*
