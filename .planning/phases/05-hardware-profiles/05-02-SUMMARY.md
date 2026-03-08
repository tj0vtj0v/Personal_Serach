---
phase: 05-hardware-profiles
plan: 02
subsystem: infra
tags: [pynvml, psutil, hardware-detection, environment-injection, fastapi-lifespan]

# Dependency graph
requires:
  - phase: 05-01-hardware-profiles
    provides: RED-phase test stubs in test_hardware.py and nvidia-ml-py/psutil deps installed
  - phase: 04-provider-abstractions
    provides: SentenceTransformersEmbeddingProvider with model_name param, factory.py get_embedding_provider()
  - phase: 03-metadata-schema
    provides: check_embedding_model_version() in version_check.py, lifespan hook in main.py
provides:
  - hardware.py with HardwareTier enum, HardwareProfile dataclass, detect_hardware_profile(), apply_hardware_defaults()
  - TIER_DEFAULTS mapping locked to CONTEXT.md values
  - EMBEDDING_MODEL env var passthrough from hardware detection through factory.py to SentenceTransformersEmbeddingProvider
  - CURRENT_EMBEDDING_MODEL read inside function body (not module-level) in version_check.py
  - Hardware detection wired as first step in main.py lifespan before DB setup and version check
affects: [06-file-crawling, 09-deployment-configs]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - os.environ.setdefault() for non-destructive env injection — user .env values are never overwritten
    - Hardware detection env override checked FIRST before GPU detection (HARDWARE_PROFILE env var)
    - pynvml wrapped with broad exception coverage (NVMLError, ImportError, OSError, bare Exception)
    - Module-level constants that depend on env vars moved inside function bodies to avoid import-time capture

key-files:
  created:
    - backend/app/hardware.py
  modified:
    - backend/app/db/version_check.py
    - backend/app/providers/factory.py
    - backend/app/main.py
    - backend/tests/db/test_version_check.py

key-decisions:
  - "os.environ.setdefault() used in apply_hardware_defaults — never os.environ[key]=value, so user .env values survive"
  - "HARDWARE_PROFILE env var checked before GPU detection — override wins, no unnecessary pynvml calls"
  - "CURRENT_EMBEDDING_MODEL moved inside check_embedding_model_version() body — was module-level, causing import-time capture before hardware detection ran"
  - "INFO startup log emitted from main.py after apply_hardware_defaults so it shows fully resolved EMBEDDING_MODEL and OLLAMA_MODEL values"
  - "pynvml exception handling catches NVMLError, ImportError, OSError, and bare Exception — all fall back to cpu-only, never crash"

patterns-established:
  - "Startup ordering: hardware detection → env injection → DB setup → version check. Hardware must be first."
  - "Env var reads that depend on startup injection must happen inside function bodies, not at import time"

requirements-completed: [INFRA-05, DEPLOY-02]

# Metrics
duration: 20min
completed: 2026-03-08
---

# Phase 5 Plan 02: Hardware Profiles (GREEN Phase) Summary

**pynvml-based GPU/VRAM detection with tier-to-model mapping injected into os.environ via setdefault(), wired as first startup step before version check reads EMBEDDING_MODEL**

## Performance

- **Duration:** 20 min
- **Started:** 2026-03-08T11:30:00Z
- **Completed:** 2026-03-08T12:00:00Z
- **Tasks:** 3
- **Files modified:** 5

## Accomplishments

- hardware.py fully implemented: HardwareTier enum, HardwareProfile frozen dataclass, _detect_gpu() with complete exception handling, detect_hardware_profile() with HARDWARE_PROFILE env override, apply_hardware_defaults() using setdefault()
- All 8 RED-phase tests from test_hardware.py now pass (GREEN phase complete)
- version_check.py pitfall fixed: CURRENT_EMBEDDING_MODEL moved from module level into function body so hardware detection env injection is read at call time, not import time
- factory.py now reads EMBEDDING_MODEL env var and passes it as model_name to SentenceTransformersEmbeddingProvider
- main.py lifespan updated: hardware detection runs first, before DB create_all and version check

## Task Commits

Each task was committed atomically:

1. **Task 1: Implement hardware.py detection module** - `fe7228d` (feat — TDD GREEN)
2. **Task 2: Fix version_check.py pitfall and factory.py EMBEDDING_MODEL passthrough** - `afeb635` (fix)
3. **Task 3: Wire hardware detection into main.py lifespan startup** - `530e06a` (feat)

## Files Created/Modified

- `backend/app/hardware.py` - New: HardwareTier, HardwareProfile, TIER_DEFAULTS, _detect_gpu(), _detect_cpu_cores(), _vram_to_tier(), detect_hardware_profile(), apply_hardware_defaults()
- `backend/app/db/version_check.py` - Fixed: CURRENT_EMBEDDING_MODEL moved inside check_embedding_model_version() function body
- `backend/app/providers/factory.py` - Fixed: get_embedding_provider() now reads EMBEDDING_MODEL env var and passes model_name to SentenceTransformersEmbeddingProvider
- `backend/app/main.py` - Updated: imports detect_hardware_profile/apply_hardware_defaults, calls them first in lifespan with INFO log of resolved tier and models
- `backend/tests/db/test_version_check.py` - Updated: replaced monkeypatch.setattr(vc_module, "CURRENT_EMBEDDING_MODEL", ...) with monkeypatch.setenv("EMBEDDING_MODEL", ...) in all 3 tests

## Decisions Made

- Used `os.environ.setdefault()` (not `os.environ[key] = value`) in `apply_hardware_defaults` — preserves any model values already set in user's .env file.
- `HARDWARE_PROFILE` env var is checked before running GPU detection — the override short-circuits pynvml entirely, returning a profile with vram_gb=None and no warning.
- `CURRENT_EMBEDDING_MODEL` moved inside the function body of `check_embedding_model_version()` rather than keeping as module-level constant. The old approach captured the env value at import time, before hardware detection could inject defaults. Moving it inside means it reads the correct value after `apply_hardware_defaults()` has run.
- The INFO startup log is emitted from main.py (not from inside detect_hardware_profile) because it needs to show the fully resolved `os.environ.get("EMBEDDING_MODEL")` and `os.environ.get("OLLAMA_MODEL")` values after `apply_hardware_defaults()` has set them.

## Deviations from Plan

None - plan executed exactly as written. The test file (test_hardware.py) was already created by plan 05-01 (RED phase). The GREEN implementation followed the spec precisely.

## Issues Encountered

None - all 8 hardware tests passed on first implementation run. Full suite of 25 tests passed after Task 2 fixes. No test regressions.

## User Setup Required

None - no external service configuration required. Hardware detection is automatic; HARDWARE_PROFILE env var override is optional and documented.

## Next Phase Readiness

- Hardware detection is fully wired: startup logs tier + model names on every launch
- EMBEDDING_MODEL flows correctly: hardware.py sets default via setdefault(), factory.py reads it, SentenceTransformersEmbeddingProvider receives it as model_name
- Phase 6 (File Crawling) can proceed — no hardware profile dependencies in that phase
- Phase 9 (Deployment Configs) will benefit from HARDWARE_PROFILE=medium/large/cpu_only override for per-target .env files

---
*Phase: 05-hardware-profiles*
*Completed: 2026-03-08*
