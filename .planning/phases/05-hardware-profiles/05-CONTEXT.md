# Phase 5: Hardware Profiles - Context

**Gathered:** 2026-03-08
**Status:** Ready for planning

<domain>
## Phase Boundary

Auto-detect available hardware at startup (GPU VRAM, CPU cores) and automatically select appropriate embedding and LLM model sizes. Allow override via env vars. No hardcoded GPU model names — detection is general and VRAM-threshold-based so the system works across any GPU, not just named targets.

</domain>

<decisions>
## Implementation Decisions

### Hardware detection approach
- Detect available VRAM (GB) and CPU core count at startup
- No hardcoded named GPU profiles (no "RTX 4070 Ti profile", no "Jetson Xavier profile")
- General VRAM-threshold logic so it works on any GPU without explicit naming

### VRAM tiers
- **Large tier**: ≥10GB VRAM → largest available embedding + LLM models
- **Medium tier**: 4–10GB VRAM → mid-sized models
- **CPU-only tier**: <4GB VRAM or no GPU detected → lightweight models only

### Model name selection per tier
- Claude's discretion — pick sensible defaults (e.g., nomic-embed-text + llama3.1:8b for large, all-MiniLM + llama3.2:3b for medium, all-MiniLM + llama3.2:1b for CPU-only)
- Selected models must be compatible with the existing `factory.py` env var pattern (OLLAMA_MODEL, EMBEDDING_PROVIDER)

### Override mechanism
- Env vars in `.env` (consistent with existing COMPOSE_FILE pattern)
- User can override detected tier or specific model via env vars (e.g., `HARDWARE_PROFILE=medium`, or directly `OLLAMA_MODEL=mistral`)
- Env var override takes precedence over auto-detected values

### Detection failure behavior
- If GPU detection fails (no driver, no pynvml, unsupported platform): log a visible WARNING and fall back to CPU-only tier
- System continues — never hard-fails on detection failure

### Startup logging
- One-line summary at INFO level on startup
- Format: e.g., `Hardware: NVIDIA GPU, 12GB VRAM → large tier (nomic-embed-text + llama3.1:8b)`
- If override active: note that override was applied

### Claude's Discretion
- Exact VRAM detection library (pynvml vs nvidia-smi subprocess vs torch.cuda)
- CPU core count detection (psutil or os.cpu_count())
- Whether to log CPU cores in the one-line summary
- Internal data structure for the hardware profile object

</decisions>

<specifics>
## Specific Ideas

- No specific references — open to standard approaches for VRAM detection
- Must integrate cleanly with existing `factory.py` (reads env vars to select providers/models)
- The `lifespan` in `main.py` is the natural startup hook for hardware detection

</specifics>

<code_context>
## Existing Code Insights

### Reusable Assets
- `factory.py`: reads `OLLAMA_MODEL`, `EMBEDDING_PROVIDER` from env — hardware profile detection should set/default these at startup
- `main.py` lifespan: startup hook already used for `check_embedding_model_version()` — hardware detection fits here

### Established Patterns
- Env var configuration: all runtime config via env vars (consistent with Docker deployment pattern)
- `.env` + compose overlay: hardware targeting already done at deploy time via `COMPOSE_FILE`

### Integration Points
- `main.py` lifespan startup → detect hardware → set default env vars if not overridden → factory reads them as normal
- `compose.yml` environment block: hardware-selected model env vars can be injected here per overlay, or set by the detection module at runtime

</code_context>

<deferred>
## Deferred Ideas

None — discussion stayed within phase scope

</deferred>

---

*Phase: 05-hardware-profiles*
*Context gathered: 2026-03-08*
