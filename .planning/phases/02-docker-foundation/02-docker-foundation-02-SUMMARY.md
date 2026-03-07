---
phase: 02-docker-foundation
plan: "02"
subsystem: infra
tags: [docker, compose, gpu, nvidia, rtx-4070ti, jetson-xavier, ollama, qdrant, svelte, fastapi]

# Dependency graph
requires:
  - phase: 02-docker-foundation plan 01
    provides: base compose.yml with four services, Dockerfiles, smoke-test script
provides:
  - GPU override file for RTX 4070 Ti (deploy.resources.reservations.devices)
  - GPU override file for Jetson Xavier (runtime: nvidia + dustynv/ollama)
  - .env with COMPOSE_FILE defaulting to CPU-only target
  - Human-verified four-container stack with all 12 smoke tests passing
affects: [03-qdrant-setup, 04-ollama-setup, 05-backend-api, 09-deployment]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Docker Compose overlay pattern for multi-target GPU/CPU switching via COMPOSE_FILE in .env
    - Jetson uses runtime: nvidia + dustynv/ollama; x86 RTX uses deploy.resources.reservations.devices
    - bash /dev/tcp healthcheck for images without wget or curl (qdrant, ollama)
    - SvelteKit hooks.server.ts to proxy /api/* to backend in production (Vite proxy is dev-only)

key-files:
  created:
    - compose.4070ti.yml
    - compose.jetson.yml
    - .env
    - frontend/src/hooks.server.ts
  modified:
    - backend/Dockerfile
    - compose.yml
    - scripts/smoke-test.sh

key-decisions:
  - "RTX 4070 Ti uses deploy.resources.reservations.devices with capabilities: [gpu]; Jetson uses runtime: nvidia + dustynv/ollama — the two mechanisms are incompatible"
  - ".env defaults to COMPOSE_FILE=compose.yml (CPU-only) so the base stack works on any machine without GPU"
  - "Backend build context changed to repo root (.) to access workspace-level uv.lock shared across Python packages"
  - "bash /dev/tcp healthcheck used for qdrant and ollama (no wget/curl in those images)"
  - "Frontend healthcheck and smoke-test target 127.0.0.1 not localhost (Alpine resolves localhost to ::1 which fails)"
  - "SvelteKit hooks.server.ts added to proxy /api/* to backend in production (Vite proxy only works in dev)"

patterns-established:
  - "Multi-target GPU pattern: base compose.yml has no GPU blocks; overlay files add GPU per target"
  - "Target switching: change one value (COMPOSE_FILE) in .env — zero other changes needed"
  - "Healthcheck strategy: Python urllib for Python-based images, bash /dev/tcp for minimal images"
  - "Production API proxy: hooks.server.ts fetch() intercept pattern for SvelteKit -> backend routing"

requirements-completed: [INFRA-02]

# Metrics
duration: 25min
completed: 2026-03-08
---

# Phase 2 Plan 02: GPU Override Files and Stack Verification Summary

**Multi-target Docker compose overlay system with GPU passthrough for RTX 4070 Ti and Jetson Xavier, human-verified with all 12 smoke tests passing across all four containers.**

## Performance

- **Duration:** ~25 min (including checkpoint verification period and auto-fixes)
- **Started:** 2026-03-07T22:48:13Z
- **Completed:** 2026-03-08T00:00:00Z (approx)
- **Tasks:** 2 of 2
- **Files modified:** 7

## Accomplishments

- GPU overlay files created for RTX 4070 Ti (deploy.resources.reservations.devices) and Jetson Xavier (runtime: nvidia + dustynv/ollama), covering the full INFRA-02 multi-target requirement
- .env defaulting to CPU-only target so the base stack works on any machine without drivers or GPU hardware
- All four containers (backend, qdrant, ollama, frontend) verified healthy with all 12 smoke tests passing on a CPU-only machine
- Five runtime fixes applied during human verification to address issues not detectable without actually running the stack

## Task Commits

Each task was committed atomically:

1. **Task 1: GPU override files and .env target setup** - `5b2ee93` (feat)
2. **Task 2: Verify full Docker stack starts healthy** - human checkpoint approved (no code commit required for this task)

**Checkpoint fixes applied during Task 2 verification:**
- `6448f67` fix(02-01): set backend build context to repo root for uv.lock access
- `17545e3` fix(02-01): copy workspace root pyproject.toml for uv lockfile resolution
- `83c67c9` fix(02-01): use wget GET instead of --spider for healthchecks
- `1173d42` fix(02-01): use bash /dev/tcp for qdrant and ollama healthchecks
- `9dcc592` fix(02-01): use wget GET for frontend healthcheck and smoke test
- `8829a24` fix(02-01): proxy /api/* to backend in production and fix healthcheck

## Files Created/Modified

- `compose.4070ti.yml` - GPU deploy block override for RTX 4070 Ti / WSL2 (backend and ollama)
- `compose.jetson.yml` - Jetson Xavier override with runtime: nvidia and dustynv/ollama image
- `.env` - Active target file (gitignored), defaults to COMPOSE_FILE=compose.yml (CPU-only)
- `backend/Dockerfile` - Build context corrected to repo root so uv.lock is accessible
- `compose.yml` - Healthchecks corrected for qdrant/ollama (bash /dev/tcp) and frontend (127.0.0.1); BACKEND_URL added to frontend env
- `scripts/smoke-test.sh` - Fixed to use 127.0.0.1 instead of localhost for Alpine compatibility
- `frontend/src/hooks.server.ts` - Added production API proxy for /api/* -> backend:8000

## Decisions Made

- Backend build context is the repo root `(.)` rather than `./backend` — necessary because uv.lock lives at the workspace root and must be in the Docker build context for `uv sync` to work
- `bash /dev/tcp host port` used as healthcheck for qdrant and ollama containers because those images ship without wget or curl
- All frontend networking targets `127.0.0.1` rather than `localhost` — Alpine Linux resolves localhost to `::1` (IPv6) by default which causes connection failures on TCP4 listeners
- `hooks.server.ts` added to SvelteKit to intercept server-side fetches and proxy /api/* to http://backend:8000 — the Vite dev proxy only applies during `vite dev`, not in the Node.js production server

## Deviations from Plan

### Auto-fixed Issues (applied during human checkpoint verification)

**1. [Rule 1 - Bug] Backend Dockerfile build context changed to repo root**
- **Found during:** Task 2 (human verification — docker compose up --build failed)
- **Issue:** Backend Dockerfile used `./backend` as build context, making `uv.lock` at the workspace root invisible to the Docker build
- **Fix:** Changed compose.yml backend build context to `.` (repo root) and updated Dockerfile COPY paths accordingly; also added `COPY pyproject.toml ./` for workspace root toml
- **Files modified:** `compose.yml`, `backend/Dockerfile`
- **Verification:** `docker compose up --build` completed successfully
- **Committed in:** `6448f67`, `17545e3`

**2. [Rule 1 - Bug] Healthchecks changed from wget --spider to bash /dev/tcp for qdrant and ollama**
- **Found during:** Task 2 (human verification — containers stuck in health: starting)
- **Issue:** qdrant and ollama images do not include wget; healthcheck commands returned "executable not found"
- **Fix:** Changed healthcheck test to `bash -c "exec 3<>/dev/tcp/localhost/PORT && echo ok"` for both services
- **Files modified:** `compose.yml`
- **Verification:** Both containers reached (healthy) status within 60s
- **Committed in:** `1173d42`

**3. [Rule 1 - Bug] Frontend healthcheck and smoke-test changed from localhost to 127.0.0.1**
- **Found during:** Task 2 (human verification — frontend healthcheck failing)
- **Issue:** Alpine Linux resolves `localhost` to `::1` (IPv6); the Node.js server listens on IPv4 `0.0.0.0` only
- **Fix:** Replaced `localhost` with `127.0.0.1` in both the compose.yml frontend healthcheck and scripts/smoke-test.sh
- **Files modified:** `compose.yml`, `scripts/smoke-test.sh`
- **Verification:** Frontend container reached (healthy) status, smoke test port-3000 check passed
- **Committed in:** `9dcc592`

**4. [Rule 2 - Missing Critical] Added hooks.server.ts to proxy /api/* to backend in production**
- **Found during:** Task 2 (human verification — frontend could reach backend in dev via Vite proxy, but not in Docker container)
- **Issue:** SvelteKit's Vite proxy (`/api` -> `localhost:8000`) only applies during `vite dev`. In the production Docker container running `node build/index.js`, no proxy exists, so server-side fetches to `/api/health` returned 404
- **Fix:** Added `frontend/src/hooks.server.ts` that intercepts `event.fetch` calls on the server and rewrites `/api/*` URLs to `http://backend:8000/api/*`; also added `BACKEND_URL=http://backend:8000` to the frontend service environment in compose.yml
- **Files modified:** `frontend/src/hooks.server.ts` (created), `compose.yml`
- **Verification:** Smoke test check for frontend API proxy passed; all 12 tests green
- **Committed in:** `8829a24`

---

**Total deviations:** 4 auto-fixed (3 bugs, 1 missing critical)
**Impact on plan:** All fixes required for the stack to actually run. None were scope creep — each was directly caused by the difference between static validation (`docker compose config`) and actually running the containers on real hardware.

## Issues Encountered

Static compose validation (`docker compose config --quiet`) passed for all files but did not catch runtime issues (missing wget in images, IPv6 localhost resolution, build context scope). The human checkpoint verification step was essential and caught all issues that static analysis missed.

## User Setup Required

None — no external service configuration required. The .env file is created by the agent with safe CPU-only defaults.

## Next Phase Readiness

- Full four-container Docker stack verified healthy and smoke-tested on CPU-only hardware
- GPU passthrough overlays ready for hardware targets (require NVIDIA Container Toolkit on host for RTX, JetPack + dustynv/ollama for Jetson)
- Phase 3 (Qdrant setup) can proceed: qdrant container is running, healthy, and reachable from backend via internal Docker network at `http://qdrant:6333`
- Phase 4 (Ollama setup) can proceed: ollama container running and reachable at `http://ollama:11434`

---
*Phase: 02-docker-foundation*
*Completed: 2026-03-08*
