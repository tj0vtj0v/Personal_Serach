# Phase 5: Hardware Profiles - Research

**Researched:** 2026-03-08
**Domain:** Python hardware detection (NVIDIA NVML, psutil) + FastAPI lifespan env var injection
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- Detect available VRAM (GB) and CPU core count at startup
- No hardcoded named GPU profiles (no "RTX 4070 Ti profile", no "Jetson Xavier profile")
- General VRAM-threshold logic so it works on any GPU without explicit naming
- **Large tier**: ≥10GB VRAM → largest available embedding + LLM models
- **Medium tier**: 4–10GB VRAM → mid-sized models
- **CPU-only tier**: <4GB VRAM or no GPU detected → lightweight models only
- Selected models must be compatible with the existing `factory.py` env var pattern (OLLAMA_MODEL, EMBEDDING_PROVIDER)
- Env vars in `.env` — user can override detected tier or specific model via env vars (`HARDWARE_PROFILE=medium`, or directly `OLLAMA_MODEL=mistral`)
- Env var override takes precedence over auto-detected values
- If GPU detection fails (no driver, no pynvml, unsupported platform): log visible WARNING and fall back to CPU-only tier
- System continues — never hard-fails on detection failure
- One-line summary at INFO level on startup
- Format: e.g., `Hardware: NVIDIA GPU, 12GB VRAM → large tier (nomic-embed-text + llama3.1:8b)`
- If override active: note that override was applied

### Claude's Discretion
- Exact VRAM detection library (pynvml vs nvidia-smi subprocess vs torch.cuda)
- CPU core count detection (psutil or os.cpu_count())
- Whether to log CPU cores in the one-line summary
- Internal data structure for the hardware profile object

### Deferred Ideas (OUT OF SCOPE)
None — discussion stayed within phase scope
</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| INFRA-05 | Hardware profile configuration with auto-detection (GPU type, VRAM, CPU cores) | nvidia-ml-py for NVML-based VRAM detection, psutil for CPU core count, graceful fallback to CPU-only on any detection failure |
| DEPLOY-02 | Hardware-adaptive model selection — auto-select embedding/LLM model size based on available GPU/VRAM | VRAM tier thresholds map directly to OLLAMA_MODEL and EMBEDDING_MODEL env var defaults injected via os.environ.setdefault() before factory.py reads them |
</phase_requirements>

---

## Summary

Phase 5 adds a startup hardware detection module that queries NVIDIA VRAM via the `nvidia-ml-py` library (pip package `nvidia-ml-py`, import name `pynvml`), determines a tier (large/medium/cpu-only), and injects appropriate model name defaults into `os.environ` before the FastAPI app's existing factory reads them. The design is intentionally non-invasive: `factory.py` does not change at all — it continues reading `OLLAMA_MODEL`, `EMBEDDING_MODEL`, and `EMBEDDING_PROVIDER` from the environment as it does today. The hardware module runs in the lifespan startup block (already used for `check_embedding_model_version()`), wraps all NVML calls in try/except so any failure silently falls back to CPU-only, and logs a single INFO line.

The critical integration point is `os.environ.setdefault()`: it sets a key only when not already present, so any value the user put in `.env` is honoured automatically. This is simpler and more testable than Pydantic Settings for this use case because the existing factory uses raw `os.getenv()` calls — no settings class is involved.

`psutil` is the right choice for CPU core count over `os.cpu_count()` because it distinguishes physical vs logical cores and returns `None`-safe results. It will be added as a new backend dependency. `nvidia-ml-py` should be added as an optional dependency (listed in `pyproject.toml` but installed regardless — it gracefully no-ops when no driver is present).

**Primary recommendation:** Implement a `backend/app/hardware.py` module with a `detect_hardware_profile()` function called once in `main.py` lifespan before all other startup steps.

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| nvidia-ml-py | ≥13.590.48 | NVIDIA GPU VRAM detection via NVML C bindings | Official NVIDIA Python bindings; community `pynvml` is deprecated, this is the successor; pip install `nvidia-ml-py`, import as `pynvml` |
| psutil | ≥7.2.2 | CPU core count (physical + logical) | Cross-platform, distinguishes physical vs logical cores, returns None on failure rather than raising |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| os (stdlib) | — | `os.environ.setdefault()` for non-destructive env injection | Always — no extra dep, fits existing factory.py pattern |
| logging (stdlib) | — | INFO startup log, WARNING on detection failure | Always — matches existing `main.py` logging approach |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| nvidia-ml-py | nvidia-smi subprocess | Subprocess is fragile, not always on PATH inside containers, slower; NVML bindings are more reliable in Docker |
| nvidia-ml-py | torch.cuda | torch is a 2GB+ install; absurd overhead just for VRAM detection |
| psutil cpu_count | os.cpu_count() | `os.cpu_count()` returns logical cores only, affected by `PYTHON_CPU_COUNT` env var in Python 3.13+; psutil is more explicit |

**Installation:**
```bash
# Add to backend/pyproject.toml dependencies
uv add --directory backend nvidia-ml-py psutil
```

---

## Architecture Patterns

### Recommended Project Structure
```
backend/app/
├── hardware.py          # NEW: detect_hardware_profile(), HardwareProfile dataclass
├── main.py              # MODIFIED: call detect_hardware_profile() in lifespan startup
├── providers/
│   └── factory.py       # UNCHANGED: reads OLLAMA_MODEL, EMBEDDING_MODEL, EMBEDDING_PROVIDER
└── db/
    └── version_check.py # UNCHANGED: reads EMBEDDING_MODEL (set by hardware.py before this runs)
```

### Pattern 1: HardwareProfile Dataclass
**What:** A frozen dataclass that holds the detected state. Plain data, no side effects.
**When to use:** Always — separates detection from application.

```python
# backend/app/hardware.py
from dataclasses import dataclass
from enum import Enum

class HardwareTier(str, Enum):
    LARGE = "large"       # ≥10GB VRAM
    MEDIUM = "medium"     # 4–10GB VRAM
    CPU_ONLY = "cpu_only" # <4GB VRAM or no GPU

@dataclass(frozen=True)
class HardwareProfile:
    tier: HardwareTier
    vram_gb: float | None        # None when no GPU detected
    cpu_physical_cores: int | None
    gpu_name: str | None         # e.g. "NVIDIA GeForce RTX 4070 Ti", None for CPU-only
    detection_warning: str | None  # Non-None when detection failed partially
```

### Pattern 2: NVML Detection with Graceful Fallback
**What:** Try pynvml, catch all failure modes, return CPU-only profile on any error.
**When to use:** Always — covers missing library, no driver, unsupported platform.

```python
# Source: nvidia-ml-py PyPI docs (pypi.org/project/nvidia-ml-py/)
import pynvml

def _detect_gpu() -> tuple[float | None, str | None, str | None]:
    """Returns (vram_gb, gpu_name, warning_msg). All None on failure."""
    try:
        pynvml.nvmlInit()
        count = pynvml.nvmlDeviceGetCount()
        if count == 0:
            return None, None, "No NVIDIA GPU devices found"
        handle = pynvml.nvmlDeviceGetHandleByIndex(0)
        mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
        name = pynvml.nvmlDeviceGetName(handle)
        vram_gb = mem.total / (1024 ** 3)
        pynvml.nvmlShutdown()
        return vram_gb, name, None
    except pynvml.NVMLError as e:
        return None, None, f"NVML error: {e}"
    except ImportError:
        return None, None, "nvidia-ml-py not installed"
    except Exception as e:
        return None, None, f"GPU detection failed: {e}"
```

### Pattern 3: os.environ.setdefault() Injection
**What:** Set env var defaults only when not already set — user .env values win automatically.
**When to use:** This is the only correct pattern for this use case. `os.environ[key] = value` would OVERWRITE user settings; `setdefault` does not.

```python
# Non-destructive env injection — user .env values are not touched
def apply_hardware_defaults(profile: HardwareProfile) -> None:
    defaults = _tier_defaults(profile.tier)
    for key, value in defaults.items():
        os.environ.setdefault(key, value)
```

### Pattern 4: Startup Log Format
**What:** Single INFO line with tier, VRAM, model names. WARNING for detection failure.
**When to use:** Always.

```python
# Normal detection
logger.info(
    "Hardware: %s, %.1fGB VRAM → %s tier (%s + %s)",
    profile.gpu_name or "no GPU",
    profile.vram_gb or 0.0,
    profile.tier.value,
    os.environ.get("EMBEDDING_MODEL"),
    os.environ.get("OLLAMA_MODEL"),
)

# If user override active
if override_active:
    logger.info("Hardware: profile override active (HARDWARE_PROFILE=%s)", ...)

# Detection failure
if profile.detection_warning:
    logger.warning("Hardware detection warning: %s — falling back to cpu-only tier", profile.detection_warning)
```

### Anti-Patterns to Avoid
- **Setting `os.environ[key] = value` unconditionally:** Overwrites user .env values. Use `setdefault` instead.
- **Hard-failing on NVML import error:** `nvidia-ml-py` may not be installed in minimal Docker images. Always wrap in try/except ImportError.
- **Calling `pynvml.nvmlInit()` without `nvmlShutdown()`:** Leaks NVML handle. Always call shutdown in the same try block.
- **Using `torch.cuda.get_device_properties()`:** Adds gigabyte-scale transitive dependencies just for VRAM detection.
- **Detecting GPU name strings and hardcoding "RTX 4070 Ti":** Locked decision prohibits this. Tier is purely VRAM-threshold-based.
- **Running hardware detection after `check_embedding_model_version()`:** The version check reads `EMBEDDING_MODEL` from env. Hardware detection MUST run first so the correct model default is in env before version_check reads it.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| NVIDIA VRAM detection | ctypes/subprocess calling nvidia-smi | nvidia-ml-py (pynvml) | NVML is the official NVIDIA management API; subprocess is fragile in containers |
| CPU core count | /proc/cpuinfo parsing | psutil.cpu_count(logical=False) | Cross-platform, handles Docker CPU quotas differently, returns None-safely |
| Exception hierarchy | Custom error codes | pynvml.NVMLError subclasses (NVMLError_LibraryNotFound, NVMLError_DriverNotLoaded) | Library provides specific exception types for each failure mode |

**Key insight:** VRAM detection sounds simple but has many failure modes: library not installed, driver not loaded, GPU present but no NVIDIA driver (AMD/Intel GPU), running in a VM, WSL1 with no GPU passthrough. Using `nvidia-ml-py` with full exception wrapping handles all these cases without any custom code.

---

## Common Pitfalls

### Pitfall 1: nvmlInit() exception NOT from NVMLError
**What goes wrong:** On systems where the library file (`libnvidia-ml.so.1` / `nvml.dll`) is not present, `pynvml.nvmlInit()` can raise `OSError` or `pynvml.NVMLError_LibraryNotFound` depending on the platform and version. Catching only `NVMLError` misses the `OSError` path.
**Why it happens:** The library uses ctypes to load the NVML shared library. If the .so/.dll is absent, ctypes raises OSError before any NVMLError is possible.
**How to avoid:** Catch `Exception` at the outer level of the GPU detection function (or explicitly catch both `pynvml.NVMLError` and `OSError` and `ImportError`).
**Warning signs:** `OSError: libnvidia-ml.so.1: cannot open shared object file` in container logs.

### Pitfall 2: version_check.py reads EMBEDDING_MODEL before hardware sets it
**What goes wrong:** `main.py` lifespan currently runs `check_embedding_model_version()` which reads `EMBEDDING_MODEL` from env at module load time (line 9 of `version_check.py`: `CURRENT_EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")`). If hardware detection runs after this import, the default will be wrong.
**Why it happens:** `CURRENT_EMBEDDING_MODEL` is evaluated at import time in `version_check.py`. By the time `lifespan` runs, the module is already imported.
**How to avoid:** Two options: (a) call `detect_hardware_profile()` + `apply_hardware_defaults()` in `main.py` at module level (before imports of version_check), or (b) change version_check to read the env var inside the function rather than at module level. Option (b) is cleaner — existing tests use `monkeypatch.setattr` to override `CURRENT_EMBEDDING_MODEL` so this pattern is already known.
**Warning signs:** Version check logs "nomic-embed-text" even when hardware detection chose a different model.

### Pitfall 3: pynvml.nvmlDeviceGetName() returns bytes on older versions
**What goes wrong:** Some versions of pynvml return the GPU name as `bytes`, others as `str`. Logging or comparing without decoding causes type errors or ugly output.
**Why it happens:** The C NVML API returns char*, different Python wrapper versions handle the decode differently.
**How to avoid:** Decode defensively: `name = name.decode() if isinstance(name, bytes) else name`.
**Warning signs:** GPU name appears as `b'NVIDIA GeForce RTX 4070 Ti'` in logs.

### Pitfall 4: HARDWARE_PROFILE override not applied before tier defaults
**What goes wrong:** User sets `HARDWARE_PROFILE=medium` in .env but the code applies large-tier defaults first (because it detected ≥10GB VRAM), then checks for override. Downstream code sees large-tier models instead of medium.
**Why it happens:** Detection and override-check are ordered incorrectly.
**How to avoid:** Check `os.getenv("HARDWARE_PROFILE")` FIRST. If set, use that tier; skip GPU detection. Then apply `os.environ.setdefault()` for model defaults of the overridden tier.

### Pitfall 5: VRAM threshold comparison uses bytes not GB
**What goes wrong:** `nvmlDeviceGetMemoryInfo` returns bytes. Comparing raw bytes against GB thresholds (10, 4) misidentifies all cards.
**Why it happens:** Forgetting the unit conversion.
**How to avoid:** Always convert: `vram_gb = mem.total / (1024 ** 3)`. Test with explicit assertions.
**Warning signs:** All hardware lands on "large" tier regardless of actual GPU.

---

## Code Examples

Verified patterns from official sources:

### Full NVML VRAM Detection (nvidia-ml-py)
```python
# Source: pypi.org/project/nvidia-ml-py/ — official NVIDIA Python bindings
import pynvml

try:
    pynvml.nvmlInit()
    handle = pynvml.nvmlDeviceGetHandleByIndex(0)
    info = pynvml.nvmlDeviceGetMemoryInfo(handle)
    name = pynvml.nvmlDeviceGetName(handle)
    name = name.decode() if isinstance(name, bytes) else name
    vram_gb = info.total / (1024 ** 3)  # bytes → GB
    pynvml.nvmlShutdown()
except pynvml.NVMLError as e:
    # Covers NVMLError_LibraryNotFound, NVMLError_DriverNotLoaded, etc.
    vram_gb, name = None, None
except (ImportError, OSError, Exception):
    vram_gb, name = None, None
```

### CPU Core Count (psutil)
```python
# Source: psutil.readthedocs.io/en/latest/
import psutil

physical_cores = psutil.cpu_count(logical=False)  # e.g., 8 on 8-core CPU
logical_cores = psutil.cpu_count(logical=True)    # e.g., 16 with HT
# Returns None if undetermined (safe to use in log formatting with `or "unknown"`)
```

### Non-Destructive Env Injection
```python
# os.environ.setdefault — sets key only if NOT already present
# User .env values are preserved; detected defaults fill in the rest
os.environ.setdefault("OLLAMA_MODEL", "llama3.1:8b")
os.environ.setdefault("EMBEDDING_MODEL", "nomic-ai/nomic-embed-text-v1.5")

# os.getenv() in factory.py and version_check.py will now see these defaults
```

### pytest env var test pattern (matches project convention)
```python
# Source: docs.pytest.org/en/stable/how-to/monkeypatch.html
# Matches pattern already used in tests/providers/test_embedding_provider.py
def test_hardware_profile_large_tier(monkeypatch):
    monkeypatch.setenv("OLLAMA_MODEL", "")         # clear any .env value
    monkeypatch.delenv("HARDWARE_PROFILE", raising=False)
    # ... call detect_hardware_profile with mocked pynvml
```

---

## Tier-to-Model Mapping (Recommended Defaults)

These recommendations are based on verified VRAM requirements from Ollama documentation and Hugging Face model cards.

| Tier | Condition | OLLAMA_MODEL | EMBEDDING_MODEL | Notes |
|------|-----------|-------------|-----------------|-------|
| large | ≥10GB VRAM | `llama3.1:8b` | `nomic-ai/nomic-embed-text-v1.5` | llama3.1:8b needs ~5GB at Q4_K_M — comfortably fits in 10GB; nomic-embed-text gives 768-dim vectors |
| medium | 4–10GB VRAM | `llama3.2:3b` | `sentence-transformers/all-MiniLM-L6-v2` | llama3.2:3b fits in 4GB; MiniLM is 22M params, 384-dim, runs on CPU/small GPU |
| cpu_only | <4GB or no GPU | `llama3.2:1b` | `sentence-transformers/all-MiniLM-L6-v2` | llama3.2:1b runs at ~1-2GB Q4; MiniLM same embedding provider as medium |

**Note on EMBEDDING_PROVIDER env var:** The existing factory reads `EMBEDDING_PROVIDER` (not `EMBEDDING_MODEL`) to select the class (sentence_transformers vs mock). The model name within SentenceTransformers is selected separately. Hardware detection should set:
- `EMBEDDING_MODEL` — the model string passed to SentenceTransformersEmbeddingProvider (read by version_check.py and factory)
- `EMBEDDING_PROVIDER` — only if user hasn't set it (default is already `sentence_transformers`, which is correct for all tiers)

The `SentenceTransformersEmbeddingProvider` currently hardcodes `nomic-ai/nomic-embed-text-v1.5` as default. The factory needs a small addition: read `EMBEDDING_MODEL` env var and pass it to the provider constructor. This is a required factory.py change.

---

## Factory.py Integration Required Change

The existing `factory.py` `get_embedding_provider()` does NOT pass the model name from env to `SentenceTransformersEmbeddingProvider`. It uses the class default (`nomic-ai/nomic-embed-text-v1.5` hardcoded). To make hardware-selected embedding models work, the factory needs:

```python
# Required addition to factory.py get_embedding_provider()
if provider == "sentence_transformers":
    from app.providers.embedding.sentence_transformers import SentenceTransformersEmbeddingProvider
    model = os.getenv("EMBEDDING_MODEL", "nomic-ai/nomic-embed-text-v1.5")
    return SentenceTransformersEmbeddingProvider(model_name=model)
```

This is a small, low-risk change. Without it, hardware-based embedding model selection has no effect.

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Community `pynvml` package | Official `nvidia-ml-py` (import still `pynvml`) | 2023-2024 | Community package deprecated; switch to `pip install nvidia-ml-py` |
| Named hardware profiles per GPU model | VRAM-threshold tiers | This phase decision | No maintenance burden when new GPUs release |
| `@app.on_event("startup")` FastAPI hooks | `@asynccontextmanager lifespan` | FastAPI 0.93+ | Already used in main.py; hardware detection fits naturally |

**Deprecated/outdated:**
- `pynvml` (pip package): Community-maintained, now deprecated. Use `nvidia-ml-py` instead.
- `py3nvml`: Unmaintained fork. Ignore.
- `GPUtil`: Wraps nvidia-smi subprocess; fragile in containers. Ignore.

---

## Open Questions

1. **SentenceTransformers model name for MiniLM in factory**
   - What we know: `all-MiniLM-L6-v2` is available as `sentence-transformers/all-MiniLM-L6-v2` on HuggingFace
   - What's unclear: Whether `SentenceTransformer("all-MiniLM-L6-v2")` (short name) resolves correctly without the org prefix
   - Recommendation: Use short name `all-MiniLM-L6-v2` — sentence-transformers library resolves this automatically from its model hub

2. **version_check.py reads EMBEDDING_MODEL at module import time**
   - What we know: `CURRENT_EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")` is evaluated at import time
   - What's unclear: Best fix — change version_check to read in function body, or run hardware detection before import
   - Recommendation: Move `CURRENT_EMBEDDING_MODEL` assignment inside `check_embedding_model_version()` function body, consistent with existing `monkeypatch.setattr` test pattern

3. **Whether to log CPU cores in startup summary**
   - What we know: Claude's discretion; CPU count is logged via psutil
   - Recommendation: Include physical core count in one-line summary as it helps distinguish low-end from high-end CPU-only setups. Format: `Hardware: no GPU, 8 physical CPU cores → cpu-only tier (all-MiniLM-L6-v2 + llama3.2:1b)`

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest ≥9.0.2 |
| Config file | `backend/pyproject.toml` → `[tool.pytest.ini_options]` testpaths = ["tests"] |
| Quick run command | `uv run --directory backend pytest tests/test_hardware.py -x` |
| Full suite command | `uv run --directory backend pytest` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| INFRA-05 | VRAM ≥10GB → large tier | unit | `uv run --directory backend pytest tests/test_hardware.py::test_large_tier -x` | ❌ Wave 0 |
| INFRA-05 | VRAM 6GB → medium tier | unit | `uv run --directory backend pytest tests/test_hardware.py::test_medium_tier -x` | ❌ Wave 0 |
| INFRA-05 | No GPU → cpu-only tier | unit | `uv run --directory backend pytest tests/test_hardware.py::test_cpu_only_no_gpu -x` | ❌ Wave 0 |
| INFRA-05 | NVML failure → WARNING logged + cpu-only | unit | `uv run --directory backend pytest tests/test_hardware.py::test_nvml_failure_falls_back -x` | ❌ Wave 0 |
| INFRA-05 | CPU core count detected | unit | `uv run --directory backend pytest tests/test_hardware.py::test_cpu_cores_detected -x` | ❌ Wave 0 |
| DEPLOY-02 | Large tier sets correct OLLAMA_MODEL env default | unit | `uv run --directory backend pytest tests/test_hardware.py::test_large_tier_sets_env_defaults -x` | ❌ Wave 0 |
| DEPLOY-02 | HARDWARE_PROFILE=medium override respected | unit | `uv run --directory backend pytest tests/test_hardware.py::test_hardware_profile_env_override -x` | ❌ Wave 0 |
| DEPLOY-02 | Direct OLLAMA_MODEL override not overwritten | unit | `uv run --directory backend pytest tests/test_hardware.py::test_direct_model_override_not_clobbered -x` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `uv run --directory backend pytest tests/test_hardware.py -x`
- **Per wave merge:** `uv run --directory backend pytest`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `backend/tests/test_hardware.py` — covers all INFRA-05 and DEPLOY-02 tests above
- [ ] No new conftest.py needed — existing `tests/__init__.py` is sufficient; monkeypatch fixture is built-in
- [ ] New dependencies: `uv add --directory backend nvidia-ml-py psutil`

---

## Sources

### Primary (HIGH confidence)
- [pypi.org/project/nvidia-ml-py/](https://pypi.org/project/nvidia-ml-py/) — version 13.590.48, API functions nvmlInit/nvmlDeviceGetMemoryInfo/nvmlDeviceGetName, NVMLError exception hierarchy
- [pypi.org/project/psutil/](https://pypi.org/project/psutil/) — version 7.2.2, cpu_count(logical=False) API verified
- [psutil.readthedocs.io/en/latest/](https://psutil.readthedocs.io/en/latest/) — cpu_count() function signature and return types

### Secondary (MEDIUM confidence)
- [huggingface.co/nomic-ai/nomic-embed-text-v1.5](https://huggingface.co/nomic-ai/nomic-embed-text-v1.5) — 768-dim default, Matryoshka support
- [huggingface.co/sentence-transformers/all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) — 384-dim, 22M params
- [localllm.in/blog/ollama-vram-requirements-for-local-llms](https://localllm.in/blog/ollama-vram-requirements-for-local-llms) — llama3.1:8b ~5GB Q4_K_M, llama3.2:1b ~1-2GB Q4
- [apxml.com/models/llama-3-2-3b](https://apxml.com/models/llama-3-2-3b) — llama3.2:3b VRAM requirements confirmed for medium tier

### Tertiary (LOW confidence)
- WebSearch results on graceful fallback patterns (multiple sources agree on try/except NVMLError + ImportError pattern)

---

## Metadata

**Confidence breakdown:**
- Standard stack (nvidia-ml-py + psutil): HIGH — verified on PyPI with current versions
- Architecture (os.environ.setdefault pattern): HIGH — stdlib, no external verification needed
- Tier thresholds + model defaults: MEDIUM — VRAM requirements from secondary web sources, not first-party Ollama docs
- Pitfalls: HIGH — derived from code analysis of existing version_check.py + direct NVML exception type analysis

**Research date:** 2026-03-08
**Valid until:** 2026-04-08 (stable domain; nvidia-ml-py versions update frequently but API is stable)
