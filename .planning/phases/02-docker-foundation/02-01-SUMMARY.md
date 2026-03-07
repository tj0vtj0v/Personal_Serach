---
phase: 02-docker-foundation
plan: 01
subsystem: infra
tags: [docker, docker-compose, uv, svelte, fastapi, qdrant, ollama, healthchecks]

# Dependency graph
requires:
  - phase: 01-project-scaffolding
    provides: FastAPI backend with uv, SvelteKit frontend with adapter-node, CORS middleware

provides:
  - backend/Dockerfile: two-stage uv-based image with Python urllib healthcheck
  - frontend/Dockerfile: two-stage adapter-node image with wget healthcheck, CMD "node build"
  - compose.yml: four-service CPU-only base with healthchecks, named volumes, personalsearch network
  - .env.example: COMPOSE_FILE documentation for all three hardware targets
  - scripts/smoke-test.sh: 12-check automated smoke test for INFRA-02 container validation
  - CORS update: backend allows both localhost:5173 (dev) and localhost:3000 (Docker)

affects: [02-02-gpu-overlays, 03-indexer, 04-search, 05-frontend-ui]

# Tech tracking
tech-stack:
  added:
    - docker-compose v2 (no version field, service_healthy conditions)
    - python:3.12-slim (backend base image)
    - node:20-alpine (frontend base image)
    - ghcr.io/astral-sh/uv (uv installer for multi-stage build)
    - qdrant/qdrant:latest
    - ollama/ollama:latest
  patterns:
    - Multi-stage Docker build with uv: install deps in builder, copy .venv to runtime
    - Multi-stage Docker build with adapter-node: npm ci + build in builder, copy build/ and node_modules
    - compose.yml base + override files for hardware target switching
    - depends_on condition: service_healthy replaces sleep-based startup scripts
    - Named volumes for data persistence (qdrant_data, ollama_models)
    - Python urllib healthcheck on slim images (no curl/wget install needed)

key-files:
  created:
    - backend/Dockerfile
    - backend/.dockerignore
    - frontend/Dockerfile
    - frontend/.dockerignore
    - compose.yml
    - .env.example
    - scripts/smoke-test.sh
  modified:
    - backend/app/main.py (added http://localhost:3000 to CORSMiddleware allow_origins)

key-decisions:
  - "compose.yml has no version field — obsolete in Compose v2, causes warnings if included"
  - "Frontend healthcheck uses wget (Alpine has it built-in); backend uses Python urllib (no extra install on slim)"
  - "DATA_MOUNT defaults to /mnt via shell default syntax so compose works on any target without a .env file"
  - "No GPU deploy blocks in base compose.yml — GPU added by overlay files in plan 02-02"
  - "backend service also depends_on ollama (healthy) to prevent startup before LLM is ready"

patterns-established:
  - "Multi-stage uv build: COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv, UV_LINK_MODE=copy for layer efficiency"
  - "SvelteKit adapter-node in Docker: always CMD node build, never nginx"
  - "Hardware target switching: COMPOSE_FILE=compose.yml:compose.4070ti.yml in .env"
  - "Smoke test pattern: bash check() function with PASS/FAIL counters, exit 1 on any failure"

requirements-completed: [INFRA-02]

# Metrics
duration: 2min
completed: 2026-03-07
---

# Phase 2 Plan 01: Docker Foundation - Base Artifacts Summary

**Four-service Docker Compose skeleton with uv-based backend, adapter-node frontend, Qdrant+Ollama with persistent named volumes, healthchecks on all services, and a 12-check smoke-test script**

## Performance

- **Duration:** 2 min
- **Started:** 2026-03-07T22:43:34Z
- **Completed:** 2026-03-07T22:45:25Z
- **Tasks:** 3
- **Files modified:** 8

## Accomplishments

- Backend Dockerfile uses two-stage uv build (deps in builder stage, .venv copied to slim runtime) with Python urllib healthcheck — no curl/wget install needed on slim images
- Frontend Dockerfile uses two-stage adapter-node build producing a Node.js server (`node build`), not static files, with wget healthcheck on Alpine
- compose.yml orchestrates all four services with `condition: service_healthy` in all depends_on, named volumes for Qdrant and Ollama data persistence, and a `personalsearch` network; no GPU deploy blocks (CPU base, GPU added by overlays)
- CORS middleware updated to allow `http://localhost:3000` alongside `http://localhost:5173` so Docker frontend can reach the backend
- .env.example documents all three COMPOSE_FILE hardware targets (VPS/CPU, 4070 Ti WSL2, Jetson Xavier) with comments
- scripts/smoke-test.sh covers 12 checks across container status, healthcheck state, network connectivity, and service responses

## Task Commits

Each task was committed atomically:

1. **Task 1: Backend Dockerfile, .dockerignore, and CORS production origin** - `b41e70a` (feat)
2. **Task 2: Frontend Dockerfile and .dockerignore** - `0d119ed` (feat)
3. **Task 3: Base compose.yml, .env.example, and smoke-test script** - `17ffd76` (feat)

**Plan metadata:** _(docs commit follows)_

## Files Created/Modified

- `backend/Dockerfile` - Two-stage uv build: builder installs deps via uv sync, runtime copies .venv; Python urllib HEALTHCHECK
- `backend/.dockerignore` - Excludes .venv, __pycache__, tests/, .pytest_cache from build context
- `frontend/Dockerfile` - Two-stage adapter-node build: builder runs npm ci + npm run build, runtime copies build/ and node_modules; wget HEALTHCHECK; CMD node build
- `frontend/.dockerignore` - Excludes node_modules, build, .svelte-kit, .env* files
- `compose.yml` - Four services, no version field, service_healthy conditions, qdrant_data + ollama_models named volumes, personalsearch network, DATA_MOUNT and ORIGIN env vars
- `.env.example` - COMPOSE_FILE options for CPU, 4070 Ti, and Jetson targets; DATA_MOUNT and ORIGIN documented
- `scripts/smoke-test.sh` - 12 automated checks: container running, health, network connectivity (backend->qdrant, backend->ollama), and service HTTP responses
- `backend/app/main.py` - Added "http://localhost:3000" to CORSMiddleware allow_origins list

## Decisions Made

- No `version:` field in compose.yml — obsolete in Compose v2, omit entirely per current spec
- Frontend healthcheck uses wget (Alpine has it built-in); backend uses Python urllib (no curl/wget install needed on slim)
- `DATA_MOUNT` defaults to `/mnt` via shell default `${DATA_MOUNT:-/mnt}` so compose works without a .env file on any target
- No GPU deploy blocks in base compose.yml — GPU passthrough added by overlay files in plan 02-02
- backend `depends_on` includes both qdrant AND ollama (both healthy) to prevent the backend from starting before the LLM service is ready
- `.env` already gitignored from Phase 1; no change needed

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required. Docker images are public; no auth needed. GPU targets require host-level NVIDIA Container Toolkit setup documented in .env.example comments and 02-RESEARCH.md.

## Next Phase Readiness

- All Docker artifacts ready for `docker compose up -d` (CPU-only, requires Docker + Docker Compose v2)
- GPU overlay files (compose.4070ti.yml, compose.jetson.yml) are the deliverable of plan 02-02
- smoke-test.sh can be run after `docker compose up -d` to validate the full stack
- Backend unit tests still pass (2/2) — CORS change is additive, not breaking

## Self-Check: PASSED

All created files confirmed present on disk:
- backend/Dockerfile: FOUND
- backend/.dockerignore: FOUND
- frontend/Dockerfile: FOUND
- frontend/.dockerignore: FOUND
- compose.yml: FOUND
- .env.example: FOUND
- scripts/smoke-test.sh: FOUND
- .planning/phases/02-docker-foundation/02-01-SUMMARY.md: FOUND

All task commits confirmed in git log:
- b41e70a (Task 1): FOUND
- 0d119ed (Task 2): FOUND
- 17ffd76 (Task 3): FOUND

---
*Phase: 02-docker-foundation*
*Completed: 2026-03-07*
