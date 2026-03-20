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

patterns-established:
  - "JetPack wheel install: /app/.venv/bin/pip install torch --index-url https://developer.download.nvidia.com/compute/redist/jp/v${JETPACK_MAJOR_MINOR}/pytorch/"

requirements-completed: []

# Metrics
duration: 5min
completed: 2026-03-20
---

# Phase 18 Plan 03: Jetson Xavier ARM64 Dockerfile Hardening Summary

**Hardened backend/Dockerfile with JETPACK_MAJOR_MINOR ARG and consolidated ARM64 block installing JetPack-compatible torch and CPU onnxruntime into .venv after first uv sync**

## Performance

- **Duration:** 5 min
- **Started:** 2026-03-20T22:22:59Z
- **Completed:** 2026-03-20T22:28:00Z
- **Tasks:** 1 of 2 (checkpoint reached — Jetson hardware validation pending)
- **Files modified:** 1

## Accomplishments

- Added `ARG JETPACK_MAJOR_MINOR=60` to Dockerfile, defaulting to JetPack 6.0
- Consolidated ARM64 conditional block: installs JetPack-compatible PyTorch from NVIDIA L4T index and CPU onnxruntime into `.venv` after first uv sync
- Removed duplicate `ARG TARGETPLATFORM` declaration (was added separately in Plan 18-01, now consolidated before first uv sync)
- ARM64 build path documented with comments explaining NVIDIA L4T PyTorch index URL pattern

## Task Commits

Each task was committed atomically:

1. **Task 1: Add JetPack torch pre-install to Dockerfile ARM64 path** - `39ef1d5` (feat)

## Files Created/Modified
- `backend/Dockerfile` - Added JETPACK_MAJOR_MINOR=60 ARG, consolidated ARM64 wheel install block (JetPack torch + CPU onnxruntime into .venv)

## Decisions Made
- Consolidated JetPack torch and CPU onnxruntime into a single ARM64 conditional block after first uv sync — cleaner than having two separate conditional RUN steps from Plan 18-01
- JETPACK_MAJOR_MINOR ARG declared before TARGETPLATFORM to keep related ARM-specific build-args together
- Used `/app/.venv/bin/pip` (not system pip) since uv creates an isolated venv that doesn't see system packages

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## Checkpoint: Jetson Xavier Smoke Run

**Task 2 (checkpoint:human-verify) — Awaiting Jetson hardware validation**

The Dockerfile is hardened and ready. Task 2 requires deploying on Jetson Xavier hardware and confirming:

1. ARM64 Docker build succeeds (no "no matching distribution found" errors)
2. Stack starts without OOM-kill (exit code 137)
3. Index run completes
4. `RECOGNITION_BATCH_SIZE=100` and `INSIGHTFACE_MODEL=buffalo_sc` confirmed active
5. `torch.cuda.is_available()` returns True (or acceptable fallback: False = CPU mode)
6. `e2e-smoke.sh` passes on Jetson (or Jetson skipped with documented rationale)

See 18-03-PLAN.md Task 2 `<how-to-verify>` section for exact commands.

**Resume signal:** Type "approved" if Jetson deploy succeeded, or "jetson-skipped" with rationale if hardware unavailable.

## User Setup Required

None - no external service configuration required beyond Jetson hardware deployment.

## Next Phase Readiness

- Task 1 complete: Dockerfile is ARM64-hardened and ready for Jetson deployment
- Pending: Jetson Xavier hardware validation (Task 2 checkpoint)
- After Jetson confirmation: Phase 18 (integration hardening) is complete — v2.0 milestone all 46 requirements validated

---
*Phase: 18-integration-hardening*
*Completed: 2026-03-20*

## Self-Check: PASSED

- `backend/Dockerfile` exists and contains JETPACK_MAJOR_MINOR: confirmed
- Commit `39ef1d5` exists: confirmed
