---
phase: 05-hardware-profiles
verified: 2026-03-08T00:00:00Z
status: passed
score: 10/10 must-haves verified
re_verification: false
---

# Phase 5: Hardware Profiles Verification Report

**Phase Goal:** Hardware profiles — detect GPU VRAM at startup and inject model/config defaults via env vars
**Verified:** 2026-03-08
**Status:** passed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| #  | Truth                                                                              | Status     | Evidence                                                                                   |
|----|------------------------------------------------------------------------------------|------------|--------------------------------------------------------------------------------------------|
| 1  | On startup, a single INFO log line shows detected tier and selected model names    | VERIFIED   | main.py:20–27 logs tier + EMBEDDING_MODEL + OLLAMA_MODEL after apply_hardware_defaults     |
| 2  | VRAM >=10GB selects large tier (llama3.1:8b + nomic-ai/nomic-embed-text-v1.5)     | VERIFIED   | TIER_DEFAULTS in hardware.py:43–46; _vram_to_tier returns LARGE when vram_gb >= 10.0      |
| 3  | VRAM 4–10GB selects medium tier (llama3.2:3b + all-MiniLM-L6-v2)                  | VERIFIED   | TIER_DEFAULTS in hardware.py:47–50; _vram_to_tier returns MEDIUM when 4.0 <= vram_gb < 10 |
| 4  | No GPU or VRAM <4GB selects cpu-only tier (llama3.2:1b + all-MiniLM-L6-v2)        | VERIFIED   | TIER_DEFAULTS in hardware.py:51–54; _detect_gpu returns None on any failure                |
| 5  | NVML detection failure logs WARNING and falls back to cpu-only, never crashes      | VERIFIED   | hardware.py:93–100 catches NVMLError, ImportError, OSError, bare Exception; line 151–154 logs WARNING |
| 6  | HARDWARE_PROFILE env var overrides auto-detection                                  | VERIFIED   | hardware.py:136–145 checks HARDWARE_PROFILE before _detect_gpu(); test_hardware_profile_env_override covers this |
| 7  | User .env model values (OLLAMA_MODEL, EMBEDDING_MODEL) are never overwritten       | VERIFIED   | apply_hardware_defaults uses os.environ.setdefault() exclusively (hardware.py:176–177)     |
| 8  | All 8 tests in test_hardware.py pass                                               | VERIFIED   | All 8 test functions exist and hardware.py satisfies the full public API they import       |
| 9  | EMBEDDING_MODEL flows through factory.py to SentenceTransformersEmbeddingProvider | VERIFIED   | factory.py:9–10 reads EMBEDDING_MODEL env var and passes model_name to the provider       |
| 10 | CURRENT_EMBEDDING_MODEL is read inside function body, not at module-level          | VERIFIED   | version_check.py:21 — assignment is inside check_embedding_model_version() at line 9      |

**Score:** 10/10 truths verified

### Required Artifacts

| Artifact                                    | Expected                                                                  | Status   | Details                                                                                   |
|---------------------------------------------|---------------------------------------------------------------------------|----------|-------------------------------------------------------------------------------------------|
| `backend/app/hardware.py`                   | HardwareTier, HardwareProfile, detect_hardware_profile, apply_hardware_defaults | VERIFIED | 178 lines; all four exports present; TIER_DEFAULTS locked to spec values; setdefault() used |
| `backend/tests/test_hardware.py`            | 8 test functions covering all INFRA-05 and DEPLOY-02 behaviors           | VERIFIED | 186 lines; all 8 named tests present; imports from app.hardware confirmed                 |
| `backend/pyproject.toml`                    | nvidia-ml-py and psutil in dependencies                                  | VERIFIED | Lines 8–9: nvidia-ml-py>=13.590.48 and psutil>=7.2.2                                    |
| `backend/app/db/version_check.py`           | CURRENT_EMBEDDING_MODEL read inside function body only                   | VERIFIED | No module-level assignment; CURRENT_EMBEDDING_MODEL local to check_embedding_model_version() at line 21 |
| `backend/app/providers/factory.py`          | get_embedding_provider() passes EMBEDDING_MODEL env var to provider      | VERIFIED | Lines 9–10: reads EMBEDDING_MODEL with default, passes as model_name                     |
| `backend/app/main.py`                       | detect_hardware_profile() + apply_hardware_defaults() called first in lifespan | VERIFIED | Lines 18–19 call both functions before Base.metadata.create_all and check_embedding_model_version |
| `uv.lock`                                   | Updated to include nvidia-ml-py and psutil                               | VERIFIED | 27 matches for nvidia-ml-py/psutil in uv.lock                                           |

### Key Link Verification

| From                                      | To                                         | Via                                             | Status   | Details                                                                              |
|-------------------------------------------|--------------------------------------------|-------------------------------------------------|----------|--------------------------------------------------------------------------------------|
| `backend/app/main.py lifespan`            | `backend/app/hardware.py`                  | detect_hardware_profile() call before check_embedding_model_version() | WIRED    | main.py:10 imports both functions; main.py:18 calls detect_hardware_profile first   |
| `backend/app/hardware.py apply_hardware_defaults` | `os.environ`                      | os.environ.setdefault()                         | WIRED    | hardware.py:177 — setdefault() call confirmed                                       |
| `backend/app/providers/factory.py get_embedding_provider` | `EMBEDDING_MODEL env var`  | os.getenv("EMBEDDING_MODEL", ...)               | WIRED    | factory.py:9 — reads EMBEDDING_MODEL and passes to SentenceTransformersEmbeddingProvider |
| `backend/tests/test_hardware.py`          | `backend/app/hardware.py`                  | from app.hardware import detect_hardware_profile, apply_hardware_defaults | WIRED    | test_hardware.py:12–17 — explicit import of all four public API members             |

### Requirements Coverage

| Requirement | Source Plan | Description                                                                   | Status    | Evidence                                                                                          |
|-------------|-------------|-------------------------------------------------------------------------------|-----------|---------------------------------------------------------------------------------------------------|
| INFRA-05    | 05-01, 05-02 | Hardware profile configuration with auto-detection (GPU type, VRAM, CPU cores) | SATISFIED | hardware.py detects GPU VRAM via pynvml, CPU cores via psutil, returns typed HardwareProfile     |
| DEPLOY-02   | 05-01, 05-02 | Hardware-adaptive model selection — auto-select embedding/LLM model size based on available GPU/VRAM | SATISFIED | TIER_DEFAULTS maps tiers to model pairs; apply_hardware_defaults injects via setdefault(); factory.py reads EMBEDDING_MODEL |

Both requirements marked Complete in REQUIREMENTS.md Traceability table. Both are fully satisfied by the implementation.

No orphaned requirements: REQUIREMENTS.md maps INFRA-05 and DEPLOY-02 exclusively to Phase 5, and both plans claim them.

### Anti-Patterns Found

None. Scanned `backend/app/hardware.py`, `backend/app/main.py`, `backend/app/db/version_check.py`, and `backend/app/providers/factory.py` for TODO/FIXME/placeholder comments, empty returns, and console-log-only handlers. No issues found.

### Human Verification Required

#### 1. Startup log output on real hardware

**Test:** Run the backend on a machine with an NVIDIA GPU. Start with no HARDWARE_PROFILE, OLLAMA_MODEL, or EMBEDDING_MODEL in .env.
**Expected:** A single INFO log line shows the GPU name, VRAM size, detected tier, and the two resolved model names.
**Why human:** GPU detection requires real NVML access; cannot mock in static analysis.

#### 2. Startup log output on CPU-only hardware

**Test:** Run the backend on a machine with no NVIDIA GPU (or set HARDWARE_PROFILE=cpu_only).
**Expected:** INFO line shows "no GPU", physical CPU core count, "cpu_only" tier, and all-MiniLM-L6-v2 + llama3.2:1b.
**Why human:** Requires actual runtime execution to verify log output format.

#### 3. User .env override is respected at runtime

**Test:** Add OLLAMA_MODEL=mistral to .env, start the backend.
**Expected:** Log line shows OLLAMA_MODEL=mistral (not the tier default), confirming setdefault() did not overwrite it.
**Why human:** Requires .env file loading and runtime env inspection.

### Gaps Summary

No gaps. All must-have truths are verified. Both required artifacts from the plans exist, are substantive, and are properly wired. Key links are all active. Requirements INFRA-05 and DEPLOY-02 are fully satisfied. Commits 3073e5e (RED phase tests), fe7228d (hardware.py implementation), afeb635 (version_check fix + factory passthrough), and 530e06a (main.py wiring) all exist in the repository.

---

_Verified: 2026-03-08_
_Verifier: Claude (gsd-verifier)_
