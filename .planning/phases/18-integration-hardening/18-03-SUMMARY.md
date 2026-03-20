---
phase: 18-integration-hardening
plan: 03
subsystem: infra
tags: [docker, arm64, jetson, pytorch, onnxruntime, jetpack]

# Dependency graph
requires:
  - phase: 18-integration-hardening
    provides: "Plan 18-01: Dockerfile TARGETPLATFORM conditional for onnxruntime; Plan 18-02: e2e-smoke.sh acceptance criteria script"
provides:
  - "backend/Dockerfile with JETPACK_MAJOR_MINOR=60 ARG and consolidated ARM64 JetPack wheel install block"
  - "Jetson Xavier deployment instructions with JetPack PyTorch and CPU onnxruntime in .venv"
  - "Formal deferral of Jetson hardware smoke run (hardware unavailable)"
affects: [compose.jetson.yml, arm64-deployment]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "ARM64 conditional wheel install: single RUN block installs JetPack torch + CPU onnxruntime into .venv after first uv sync"
    - "JETPACK_MAJOR_MINOR build-arg: defaults to 60 (JetPack 6.0), overridable with --build-arg for 5.x boards"

key-files:
  created: []
  modified:
    - backend/Dockerfile

key-decisions:
  - "Consolidated ARM64 wheel block: JetPack torch + CPU onnxruntime installed together into .venv after first uv sync — replaces the two-step approach from Plan 18-01 with a single conditional block"
  - "JETPACK_MAJOR_MINOR=60 default targets JetPack 6.0; boards on 5.x override via --build-arg JETPACK_MAJOR_MINOR=50"
  - "ARG TARGETPLATFORM declared once before first uv sync — eliminates duplicate ARG warning from BuildKit"
  - "Jetson Xavier hardware validation deferred — hardware not available at time of execution; plan 18-03 done criteria explicitly allows jetson-skipped with documented rationale"

patterns-established:
  - "JetPack wheel install: /app/.venv/bin/pip install torch --index-url https://developer.download.nvidia.com/compute/redist/jp/v${JETPACK_MAJOR_MINOR}/pytorch/"

requirements-completed: []

# Metrics
duration: 10min
completed: 2026-03-20
---

# Phase 18 Plan 03: Jetson Xavier ARM64 Dockerfile Hardening Summary

**Hardened backend/Dockerfile with JETPACK_MAJOR_MINOR ARG and consolidated ARM64 JetPack torch + CPU onnxruntime wheel block; Jetson Xavier hardware smoke run formally deferred (hardware unavailable)**

## Performance

- **Duration:** 10 min (Task 1 automated; Task 2 deferred with user signal "jetson-skipped")
- **Started:** 2026-03-20T22:22:59Z
- **Completed:** 2026-03-20T22:32:39Z
- **Tasks:** 2 of 2 (Task 1 complete; Task 2 deferred per plan's accepted skip path)
- **Files modified:** 1

## Accomplishments

- Added `ARG JETPACK_MAJOR_MINOR=60` to Dockerfile, defaulting to JetPack 6.0
- Consolidated ARM64 conditional block: installs JetPack-compatible PyTorch from NVIDIA L4T index and CPU onnxruntime into `.venv` after first uv sync
- Removed duplicate `ARG TARGETPLATFORM` declaration (was added separately in Plan 18-01, now consolidated before first uv sync)
- ARM64 build path documented with comments explaining NVIDIA L4T PyTorch index URL pattern
- Jetson Xavier hardware validation deferred — user signalled "jetson-skipped"; hardware not currently available

## Task Commits

Each task was committed atomically:

1. **Task 1: Add JetPack torch pre-install to Dockerfile ARM64 path** - `39ef1d5` (feat)
2. **Task 2: Jetson Xavier ARM64 deployment smoke run** - Deferred (no code changes; hardware unavailable; user signal: "jetson-skipped")

**Plan metadata:** (docs commit — created below)

## Files Created/Modified

- `backend/Dockerfile` - Added JETPACK_MAJOR_MINOR=60 ARG, consolidated ARM64 wheel install block (JetPack torch + CPU onnxruntime into .venv)

## Decisions Made

- Consolidated JetPack torch and CPU onnxruntime into a single ARM64 conditional block after first uv sync — cleaner than two separate conditional RUN steps from Plan 18-01
- JETPACK_MAJOR_MINOR ARG declared before TARGETPLATFORM to keep related ARM-specific build-args together
- Used `/app/.venv/bin/pip` (not system pip) since uv creates an isolated venv that does not see system packages
- Jetson Xavier smoke run deferred per plan's accepted exit path: "skipped with documented rationale if hardware unavailable"

## Deviations from Plan

None - plan executed exactly as written for Task 1. Task 2 used the plan's documented deferral path (jetson-skipped).

## Issues Encountered

None during automated execution. Jetson hardware was unavailable for Task 2.

## Jetson Validation — Deferred

**Status:** Hardware not available at time of execution.

**What to validate when Jetson hardware becomes available:**

1. ARM64 Docker build succeeds (no "no matching distribution found" errors):
   ```bash
   docker buildx build --platform linux/arm64 --build-arg JETPACK_MAJOR_MINOR=60 -f backend/Dockerfile . --progress=plain
   ```
2. Stack starts without OOM-kill (exit code 137):
   ```bash
   docker compose -f compose.yml -f compose.jetson.yml up -d
   ```
3. Index run completes and `RECOGNITION_BATCH_SIZE=100` + `INSIGHTFACE_MODEL=buffalo_sc` confirmed active
4. `torch.cuda.is_available()` returns True inside container (or acceptable fallback: False = CPU mode)
5. `scripts/e2e-smoke.sh` passes on Jetson

See `18-03-PLAN.md` Task 2 `<how-to-verify>` section for the full step-by-step command sequence.

## User Setup Required

None — no external service configuration required beyond Jetson hardware deployment when available.

## Next Phase Readiness

- Phase 18 (Integration Hardening) is complete for all currently available hardware
- v2.0 milestone fully verified on Windows RTX 4070 Ti (Plan 18-02)
- `backend/Dockerfile` ARM64 path is production-ready pending hardware confirmation
- `scripts/e2e-smoke.sh` is the canonical acceptance criteria gate for both hardware targets
- Jetson Xavier validation is the only remaining open item for full v2.0 hardware coverage

---
*Phase: 18-integration-hardening*
*Completed: 2026-03-20*

## Self-Check: PASSED

- `backend/Dockerfile` exists and contains JETPACK_MAJOR_MINOR: confirmed
- Commit `39ef1d5` exists: confirmed
- `18-03-SUMMARY.md` written with Jetson deferral documented: confirmed
