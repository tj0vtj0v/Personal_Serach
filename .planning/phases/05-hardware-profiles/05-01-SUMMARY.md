---
phase: 05-hardware-profiles
plan: 01
subsystem: infra
tags: [pynvml, nvidia-ml-py, psutil, hardware-detection, tdd, pytest]

# Dependency graph
requires:
  - phase: 04-provider-abstractions
    provides: factory.py env var pattern (OLLAMA_MODEL, EMBEDDING_MODEL) that hardware.py must set defaults for
provides:
  - RED-phase test contract in backend/tests/test_hardware.py (8 failing tests)
  - nvidia-ml-py and psutil dependencies declared in backend/pyproject.toml
affects:
  - 05-02 (GREEN phase implements app/hardware.py to satisfy these tests)

# Tech tracking
tech-stack:
  added:
    - nvidia-ml-py>=13.590.48 (NVML-based GPU VRAM detection, pip package; import name is pynvml)
    - psutil>=7.2.2 (CPU physical core count via cpu_count(logical=False))
  patterns:
    - TDD RED phase — tests define public API contract before any implementation exists
    - monkeypatch.setattr("pynvml.nvmlInit", ...) pattern for mocking NVML without real hardware

key-files:
  created:
    - backend/tests/test_hardware.py
  modified:
    - backend/pyproject.toml
    - uv.lock

key-decisions:
  - "Use nvidia-ml-py (not community pynvml) — official NVIDIA bindings, pynvml package is deprecated"
  - "Test file imports from app.hardware to lock in the exact public API contract before implementation"
  - "monkeypatch pynvml at module level (pynvml.nvmlInit) not at app.hardware to match how hardware.py will call the library"

patterns-established:
  - "Pattern: GPU mock uses class FakeMemInfo with .total = int(GB * 1024**3) to simulate nvmlDeviceGetMemoryInfo return"
  - "Pattern: Each test clears HARDWARE_PROFILE, OLLAMA_MODEL, EMBEDDING_MODEL via monkeypatch.delenv(raising=False) for isolation"
  - "Pattern: OSError path tested separately from NVMLError path (covers libnvidia-ml.so.1 absent scenario)"

requirements-completed:
  - INFRA-05
  - DEPLOY-02

# Metrics
duration: 3min
completed: 2026-03-08
---

# Phase 5 Plan 01: Hardware Profiles RED Phase Summary

**8 pytest RED-phase stubs for NVML/psutil hardware detection using nvidia-ml-py + psutil, all failing on ModuleNotFoundError for app.hardware**

## Performance

- **Duration:** 3 min
- **Started:** 2026-03-08T20:14:24Z
- **Completed:** 2026-03-08T20:17:30Z
- **Tasks:** 1
- **Files modified:** 3

## Accomplishments
- Added `nvidia-ml-py>=13.590.48` and `psutil>=7.2.2` to `backend/pyproject.toml` via `uv add`
- Wrote 8 test stubs in `backend/tests/test_hardware.py` covering all INFRA-05 and DEPLOY-02 behaviors
- RED phase confirmed: all tests fail with `ModuleNotFoundError: No module named 'app.hardware'` (not SyntaxError)
- Established exact public API contract: `detect_hardware_profile()`, `apply_hardware_defaults()`, `HardwareProfile`, `HardwareTier`

## Task Commits

Each task was committed atomically:

1. **Task 1: Install dependencies and write RED-phase test stubs** - `3073e5e` (test)

**Plan metadata:** (docs commit follows this summary)

_Note: TDD task has a single test commit — GREEN phase commit will be in Plan 05-02._

## Files Created/Modified
- `backend/tests/test_hardware.py` - 8 failing tests defining the hardware.py public API contract
- `backend/pyproject.toml` - Added nvidia-ml-py>=13.590.48 and psutil>=7.2.2 to dependencies
- `uv.lock` - Updated to include nvidia-ml-py and psutil packages

## Decisions Made
- Used `monkeypatch.setattr("pynvml.nvmlInit", ...)` targeting the module-level attribute (not `app.hardware.pynvml`) so tests mock at the library call site — consistent with how hardware.py will import pynvml directly
- `FakeMemInfo` helper class pattern used for VRAM simulation (cleaner than namedtuple for this use case)
- Both `NVMLError` and `OSError` paths are tested separately (test_cpu_only_no_gpu vs test_nvml_failure_falls_back) to cover the two distinct failure modes documented in RESEARCH.md Pitfall 1

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- RED phase fully established: 8 tests, all with correct ImportError failure
- Plan 05-02 (GREEN phase) can now implement `backend/app/hardware.py` to satisfy these tests
- No blockers — uv.lock updated, pynvml and psutil importable in the test environment

---
*Phase: 05-hardware-profiles*
*Completed: 2026-03-08*
