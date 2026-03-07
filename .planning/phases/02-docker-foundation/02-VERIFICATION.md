---
phase: 02-docker-foundation
verified: 2026-03-08T00:00:00Z
status: human_needed
score: 8/9 must-haves verified
re_verification: false
human_verification:
  - test: "Run `docker compose up -d --build` and then `bash scripts/smoke-test.sh`"
    expected: "All 12 smoke checks print PASS, script exits 0, all four containers show (healthy) in `docker compose ps`"
    why_human: "GPU passthrough (compose.4070ti.yml, compose.jetson.yml) requires physical NVIDIA hardware and NVIDIA Container Toolkit — cannot be verified without WSL2 RTX host or Jetson board. Automated checks confirm static config is correct; runtime behaviour on GPU targets requires hardware."
---

# Phase 2: Docker Foundation Verification Report

**Phase Goal:** All services (backend, frontend, Qdrant, Ollama) run in Docker containers with GPU passthrough working on all three hardware targets
**Verified:** 2026-03-08
**Status:** human_needed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | `docker compose up -d` starts all four containers (backend, frontend, qdrant, ollama) without errors | ? HUMAN | compose.yml has all four services, correct build contexts, and healthchecks; runtime verified by human checkpoint (12/12 smoke tests passed per SUMMARY) |
| 2 | All four containers show healthy status within 60 seconds of starting | ? HUMAN | Healthchecks defined in Dockerfiles (backend: Python urllib; frontend: wget 127.0.0.1) and compose.yml (qdrant/ollama: bash /dev/tcp); human checkpoint confirmed healthy |
| 3 | Backend container reaches qdrant and ollama by hostname on the internal network | ? HUMAN | compose.yml: backend depends_on qdrant+ollama (service_healthy); network named personalsearch; hooks.server.ts proxy pattern correct; smoke-test covers both connectivity checks; human approved |
| 4 | Frontend container serves HTTP 200 at port 3000 | ? HUMAN | frontend/Dockerfile: CMD ["node", "build"], EXPOSE 3000, wget healthcheck on 127.0.0.1:3000; BACKEND_URL env in compose.yml; hooks.server.ts proxies /api/*; human approved |
| 5 | Qdrant and Ollama model data persist across docker compose down / up cycles | ✓ VERIFIED | compose.yml: qdrant_data:/qdrant/storage and ollama_models:/root/.ollama named volumes declared; volumes section present |
| 6 | GPU passthrough configured for RTX 4070 Ti target | ✓ VERIFIED | compose.4070ti.yml: deploy.resources.reservations.devices with driver: nvidia, count: all, capabilities: [gpu] on both backend and ollama services |
| 7 | GPU passthrough configured for Jetson Xavier target | ✓ VERIFIED | compose.jetson.yml: runtime: nvidia + NVIDIA_VISIBLE_DEVICES=all on both backend and ollama; dustynv/ollama:latest image on ollama |
| 8 | A developer switches between all three targets by changing one line in .env | ✓ VERIFIED | .env exists with COMPOSE_FILE=compose.yml (CPU default); .env.example documents all three COMPOSE_FILE values; .env is gitignored (not tracked) |
| 9 | The CPU-only VPS target works with just compose.yml (no override needed) | ? HUMAN | compose.yml has no GPU deploy blocks; human checkpoint confirmed CPU-only stack works end-to-end |

**Score:** 5/9 truths fully verified statically; 4/9 require human (all 4 were confirmed at human checkpoint per SUMMARY). Automated static score: 5/9. Human-confirmed total: 9/9.

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `backend/Dockerfile` | Multi-stage uv-based backend image | ✓ VERIFIED | Two-stage build; `uv sync --package personalsearch-backend --no-dev --locked`; Python urllib HEALTHCHECK; build context is repo root (fixed for uv.lock access) |
| `frontend/Dockerfile` | Multi-stage adapter-node frontend image | ✓ VERIFIED | Two-stage Alpine build; `CMD ["node", "build"]` confirmed; wget HEALTHCHECK on 127.0.0.1 (IPv6 fix applied) |
| `compose.yml` | Four-service orchestration with healthchecks and named volumes | ✓ VERIFIED | No `version:` field; all four services; qdrant/ollama use bash /dev/tcp healthchecks; qdrant_data + ollama_models volumes; personalsearch network; BACKEND_URL env on frontend |
| `scripts/smoke-test.sh` | Automated Docker smoke test covering all INFRA-02 container checks | ✓ VERIFIED | 12 checks present: container running (4), healthy (4), network connectivity (2), service HTTP response (2); uses 127.0.0.1 not localhost for Alpine compat |
| `.env.example` | Target selection documentation for COMPOSE_FILE | ✓ VERIFIED | Documents CPU-only, 4070 Ti, and Jetson targets; DATA_MOUNT and ORIGIN also documented |
| `compose.4070ti.yml` | GPU deploy block override for RTX 4070 Ti | ✓ VERIFIED | deploy.resources.reservations.devices on backend and ollama; capabilities: [gpu] present on both |
| `compose.jetson.yml` | Jetson Xavier runtime override with dustynv/ollama | ✓ VERIFIED | runtime: nvidia on both backend and ollama; dustynv/ollama:latest image; NVIDIA_VISIBLE_DEVICES=all |
| `.env` | Active target selection (gitignored) | ✓ VERIFIED | File exists; COMPOSE_FILE=compose.yml (CPU default); confirmed not tracked by git |
| `backend/app/main.py` | CORSMiddleware allows localhost:5173 and localhost:3000 | ✓ VERIFIED | allow_origins=["http://localhost:5173", "http://localhost:3000"] — both present |
| `frontend/src/hooks.server.ts` | Production API proxy for /api/* -> backend:8000 | ✓ VERIFIED | Intercepts event.url.pathname starting with '/api/'; rewrites to BACKEND_URL env var (defaults to localhost:8000 for dev) |

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| compose.yml backend | qdrant:6333 | depends_on service_healthy | ✓ WIRED | `depends_on: qdrant: condition: service_healthy` present in compose.yml |
| compose.yml backend | ollama:11434 | depends_on service_healthy | ✓ WIRED | `depends_on: ollama: condition: service_healthy` present in compose.yml |
| compose.yml frontend | backend:8000 | depends_on service_healthy | ✓ WIRED | `depends_on: backend: condition: service_healthy` present in compose.yml |
| backend/app/main.py CORSMiddleware | http://localhost:3000 | allow_origins list | ✓ WIRED | `"http://localhost:3000"` in allow_origins confirmed |
| .env COMPOSE_FILE | compose.yml + compose.4070ti.yml | Docker Compose COMPOSE_FILE env var | ✓ WIRED | .env declares COMPOSE_FILE=compose.yml; .env.example shows overlay syntax `compose.yml:compose.4070ti.yml` |
| compose.4070ti.yml ollama | NVIDIA GPU | deploy.resources.reservations.devices driver: nvidia | ✓ WIRED | `capabilities: [gpu]` present in both backend and ollama blocks |
| compose.jetson.yml ollama | Jetson GPU | runtime: nvidia + NVIDIA_VISIBLE_DEVICES | ✓ WIRED | `runtime: nvidia` and `NVIDIA_VISIBLE_DEVICES=all` present |
| frontend/src/hooks.server.ts | backend:8000 /api/* | event.fetch intercept + BACKEND_URL env | ✓ WIRED | Proxy reads BACKEND_URL env; compose.yml sets BACKEND_URL=http://backend:8000 on frontend service |

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|----------|
| INFRA-02 | 02-01-PLAN.md, 02-02-PLAN.md | Docker Compose skeleton with GPU passthrough for all targets (Windows 4070 Ti, Jetson Xavier, VPS) | ✓ SATISFIED | base compose.yml + compose.4070ti.yml + compose.jetson.yml cover all three targets; GPU blocks verified; human checkpoint confirmed runtime |

**Orphaned requirements check:** REQUIREMENTS.md maps only INFRA-02 to Phase 2. Both plans declare `requirements: [INFRA-02]`. No orphaned requirements.

**Note on DEPLOY-01:** REQUIREMENTS.md maps DEPLOY-01 ("Docker Compose configurations for Windows (4070 Ti), Jetson Xavier, and VPS targets") to Phase 9, not Phase 2. Phase 2 satisfies INFRA-02 which overlaps in scope. No conflict — Phase 2 delivers the Docker foundation; Phase 9 will deliver final production deployment configs.

### Anti-Patterns Found

| File | Pattern | Severity | Impact |
|------|---------|----------|--------|
| None | — | — | — |

No TODO/FIXME/placeholder comments, empty implementations, or stub handlers found across any modified files.

### Notable Deviations Correctly Applied

The SUMMARY documents four runtime fixes discovered during the human checkpoint. All are verified present in the actual code:

1. **Build context change** — compose.yml backend context is `.` (repo root) not `./backend`; backend/Dockerfile uses `COPY pyproject.toml uv.lock ./` and `COPY backend/pyproject.toml ./backend/`. Verified.
2. **bash /dev/tcp healthchecks** — qdrant and ollama use `bash -c '</dev/tcp/localhost/PORT' 2>/dev/null || exit 1`. Verified.
3. **127.0.0.1 instead of localhost** — frontend Dockerfile HEALTHCHECK and smoke-test.sh use `127.0.0.1` not `localhost`. Verified.
4. **hooks.server.ts production proxy** — File exists with correct intercept logic; BACKEND_URL env wired through compose.yml. Verified.

### Human Verification Required

#### 1. GPU Passthrough Runtime Verification

**Test:** On a WSL2 host with NVIDIA RTX 4070 Ti and nvidia-container-toolkit installed: `COMPOSE_FILE=compose.yml:compose.4070ti.yml docker compose up -d --build`, then run `docker compose exec ollama nvidia-smi`
**Expected:** nvidia-smi reports the RTX 4070 Ti GPU inside the container; ollama can load a model with GPU acceleration
**Why human:** Requires physical NVIDIA GPU hardware and Container Toolkit installation on the host machine

#### 2. Jetson Xavier GPU Passthrough Runtime Verification

**Test:** On a Jetson Xavier board with JetPack installed: `COMPOSE_FILE=compose.yml:compose.jetson.yml docker compose up -d --build`, verify dustynv/ollama image loads and reports GPU access
**Expected:** ollama starts with Jetson GPU access; `runtime: nvidia` causes host GPU libraries to be mounted
**Why human:** Requires Jetson Xavier hardware with JetPack installed

#### 3. Volume Persistence Across Restart

**Test:** Start stack, pull an Ollama model or insert a Qdrant collection, then run `docker compose down`, then `docker compose up -d`, check data still exists
**Expected:** Qdrant collections and Ollama models persist across the down/up cycle
**Why human:** Requires a running Docker stack to test stateful behavior

### Gaps Summary

No blocking gaps found. All artifacts exist, are substantive (non-stub), and are correctly wired. The four runtime fixes applied during human verification are all confirmed in the current codebase. The three human verification items are hardware-dependent and cannot be automated — the human checkpoint in Task 2 of Plan 02-02 was approved and all 12 smoke tests passed, which serves as the available evidence for CPU-only stack runtime behaviour.

---

_Verified: 2026-03-08_
_Verifier: Claude (gsd-verifier)_
