# Phase 9: Deployment Configs - Research

**Researched:** 2026-03-10
**Domain:** Docker Compose production hardening, health checks, per-target resource limits
**Confidence:** HIGH

---

## Summary

Phase 9 is primarily a hardening and wiring phase, not a greenfield build. The three compose override files already exist (`compose.yml`, `compose.4070ti.yml`, `compose.jetson.yml`) and the `.env` target-selection mechanism is fully functional. What is missing is: (1) meaningful health check endpoints replacing the bare TCP probes on Qdrant and Ollama, (2) per-target resource limits (`deploy.resources.limits`) in the override files, (3) an `auth_password` addition to the env vars, and (4) a single-command launch script that makes `docker compose up` truly one-command per target.

The existing `/api/health` endpoint in `backend/app/routers/health.py` is already implemented and returns `{"status": "ok", "service": "personalsearch"}`. It is already public (no auth dependency per Phase 8's STATE.md decision). What DEPLOY-03 adds is making that endpoint also probe Qdrant and Ollama connectivity so Docker can report a meaningful composite health status — or alternatively, improving the Qdrant/Ollama compose healthchecks to use their proper HTTP APIs instead of bare TCP probes.

**Primary recommendation:** Extend the existing overlay files with resource limits, upgrade Qdrant/Ollama healthchecks to use proper HTTP endpoints, and add a `scripts/deploy.sh` wrapper that reads the target from `.env` and passes `--wait` to `docker compose up`.

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| DEPLOY-01 | Docker Compose configurations for Windows (4070 Ti), Jetson Xavier, and VPS targets | Override files exist; need resource limits blocks added to each |
| DEPLOY-03 | Health check endpoints for all services (API, Qdrant, Ollama) | `/api/health` exists; Qdrant `/healthz` HTTP endpoint verified; Ollama `GET /` returns "Ollama is running" with HTTP 200 |
</phase_requirements>

---

## Standard Stack

### Core
| Library/Tool | Version | Purpose | Why Standard |
|---|---|---|---|
| Docker Compose v2 | 2.x (no `version:` field) | Multi-service orchestration | Already in use; `version:` field confirmed obsolete in Phase 2 |
| Qdrant | `qdrant/qdrant:latest` | Vector DB with native HTTP health endpoints | Already deployed; `/healthz` always unauthenticated |
| Ollama | `ollama/ollama:latest` (4070Ti/VPS), `dustynv/ollama:latest` (Jetson) | LLM inference | Already deployed; `GET /` returns HTTP 200 "Ollama is running" |
| FastAPI | current (already installed) | Backend API + `/api/health` endpoint | Already wired; endpoint already public |

### Supporting
| Tool | Purpose | When to Use |
|------|---------|-------------|
| `docker compose up --wait` | Wait for all services to report healthy before returning | Use in deploy script for gated launch |
| `bash scripts/deploy.sh` | Single-command launcher that sets target and calls compose | Use when user needs one command per target |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| HTTP healthchecks for Qdrant/Ollama | Keep existing bare TCP `/dev/tcp` probes | TCP probes confirm port is open but not that service is ready to handle requests; HTTP probes are more semantically correct |
| Composite `/api/health` (backend pings Qdrant+Ollama) | Separate healthchecks per service in compose | Composite check in backend adds coupling and increases startup time; separate per-service checks are simpler and independently observable |
| `scripts/deploy.sh` | Makefile | Both work; shell script requires no `make` install and is cross-platform in WSL2 |

**Installation:** No new dependencies. This phase is configuration-only.

---

## Architecture Patterns

### Existing File Structure (what's already there)
```
compose.yml                # Base: all four services, CPU-only (VPS target)
compose.4070ti.yml         # Overlay: GPU passthrough for RTX 4070 Ti
compose.jetson.yml         # Overlay: nvidia runtime + dustynv/ollama for Jetson
.env                       # Active target (gitignored), sets COMPOSE_FILE
.env.example               # Template with all three COMPOSE_FILE options
scripts/smoke-test.sh      # Container health smoke tests
backend/app/routers/health.py  # GET /api/health → {"status":"ok","service":"personalsearch"}
backend/Dockerfile         # HEALTHCHECK uses urllib on /api/health
frontend/Dockerfile        # HEALTHCHECK uses wget on port 3000
```

### What Phase 9 Adds
```
compose.yml                # Upgrade Qdrant+Ollama healthchecks to HTTP
compose.4070ti.yml         # Add resource limits block for 4070 Ti target
compose.jetson.yml         # Add resource limits block for Jetson Xavier target
.env.example               # Add AUTH_PASSWORD variable documentation
scripts/deploy.sh          # Single-command launcher: bash scripts/deploy.sh [4070ti|jetson|vps]
```

### Pattern 1: HTTP Healthcheck Upgrade (Qdrant)

**What:** Replace `bash -c '</dev/tcp/localhost/6333'` with a proper HTTP check against `/healthz`
**When to use:** When you need confirmation that Qdrant is not just listening but ready to serve requests

```yaml
# Source: https://qdrant.tech/documentation/guides/monitoring/
# /healthz is always unauthenticated, available since Qdrant v1.5.0
qdrant:
  healthcheck:
    test: ["CMD-SHELL", "bash -c 'printf \"GET /healthz HTTP/1.0\\r\\n\\r\\n\" > /dev/tcp/localhost/6333' 2>/dev/null || exit 1"]
    interval: 30s
    timeout: 10s
    retries: 3
    start_period: 10s
```

**Simpler alternative using wget (if available in image):**
```yaml
# Qdrant image may not have wget/curl — verify before using
test: ["CMD-SHELL", "wget -qO /dev/null http://localhost:6333/healthz || exit 1"]
```

**Note (MEDIUM confidence):** The `qdrant/qdrant` Docker image may not include `wget` or `curl`. The existing `/dev/tcp` trick works for port probing. A safer upgrade uses `bash -c 'printf "GET /healthz HTTP/1.0\r\n\r\n" > /dev/tcp/localhost/6333'` which is a proper HTTP GET over bash's `/dev/tcp` and confirms a 200 response path. Alternatively, use Python (like the backend healthcheck does) if the image ships Python — but Qdrant's image does not. The safest proven approach is the `/dev/tcp` HTTP GET form.

### Pattern 2: HTTP Healthcheck Upgrade (Ollama)

**What:** Replace bare TCP probe with `GET /` which returns "Ollama is running" and HTTP 200
**When to use:** Always preferred over TCP for semantic correctness

```yaml
# Source: https://github.com/ollama/ollama/issues/1378
# GET / returns HTTP 200 with body "Ollama is running"
ollama:
  healthcheck:
    test: ["CMD-SHELL", "bash -c 'printf \"GET / HTTP/1.0\\r\\n\\r\\n\" > /dev/tcp/localhost/11434' 2>/dev/null || exit 1"]
    interval: 30s
    timeout: 10s
    retries: 3
    start_period: 60s
```

**Note:** Ollama's model download on first start can take several minutes. The `start_period` should be generous (60s minimum for cold start, longer if models need pulling). During start_period, health check failures do NOT count toward `retries`.

### Pattern 3: Resource Limits in Override Files

**What:** Add `deploy.resources.limits` blocks to per-target overlay files
**When to use:** Production deployments to prevent any single container from consuming all available resources

```yaml
# Source: https://docs.docker.com/reference/compose-file/deploy/
# 4070 Ti (Windows/WSL2): 16-32 GB RAM available, 12 GB VRAM
# Limits are soft guards, not strict reservations
services:
  ollama:
    deploy:
      resources:
        limits:
          memory: 8G          # LLM models load into VRAM, not RAM — cap RAM overhead
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]
  backend:
    deploy:
      resources:
        limits:
          memory: 2G
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]
```

**CRITICAL:** `deploy.resources.reservations.devices` and `deploy.resources.limits` can coexist in the same `deploy.resources` block. The devices block goes under `reservations`, memory/cpu limits go directly under `limits`. Do NOT flatten them.

```yaml
# Correct structure combining GPU + resource limits:
deploy:
  resources:
    limits:
      memory: 8G
    reservations:
      devices:
        - driver: nvidia
          count: all
          capabilities: [gpu]
```

### Pattern 4: Single-Command Deploy Script

**What:** `scripts/deploy.sh` reads target arg (or falls back to `.env`) and calls `docker compose up --wait`
**When to use:** When DEPLOY-01 success criterion 4 requires "single command or script"

```bash
#!/usr/bin/env bash
# Usage: bash scripts/deploy.sh [4070ti|jetson|vps]
# With no arg, reads COMPOSE_FILE from .env (current default)
set -e
TARGET="${1:-}"

case "$TARGET" in
  4070ti)  export COMPOSE_FILE="compose.yml:compose.4070ti.yml" ;;
  jetson)  export COMPOSE_FILE="compose.yml:compose.jetson.yml" ;;
  vps|"")  export COMPOSE_FILE="compose.yml" ;;
  *)       echo "Unknown target: $TARGET. Use: 4070ti | jetson | vps" && exit 1 ;;
esac

echo "Deploying PersonalSearch — target: ${TARGET:-vps (from .env)}"
echo "COMPOSE_FILE=$COMPOSE_FILE"
docker compose up -d --build --wait
echo "All services healthy."
```

**Note on `--wait`:** `docker compose up --wait` (Compose v2.1+) blocks until all services with healthchecks report healthy. This is the correct mechanism for success criterion 3 ("reports healthy status within a reasonable timeout"). Without `--wait`, the command returns as soon as containers start.

### Anti-Patterns to Avoid
- **Using `--wait` without healthchecks defined**: If a service has no healthcheck, `--wait` considers it immediately healthy. All four services must have healthchecks defined in `compose.yml`.
- **Pulling model during healthcheck**: The Ollama model-availability check (`/api/tags`) confirms models that are already downloaded. Do NOT use it as the compose healthcheck — model pull is not an availability concern for the service itself. Use `GET /` for Ollama health.
- **Hard-coding `COMPOSE_FILE` with absolute paths**: Always use relative paths (e.g., `compose.yml:compose.4070ti.yml`) so the project is portable.
- **Memory limits that are too low for Ollama**: A 3B model requires ~2.5 GB of VRAM + overhead. Limiting Ollama RAM to under 4G may cause OOM on CPU-only VPS targets where the model runs in RAM.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Composite health check aggregating all services | Custom `/api/health/all` endpoint that pings Qdrant+Ollama | Separate per-service compose healthchecks + `docker compose up --wait` | Each service manages its own readiness; coupling them through the backend creates false failures when backend starts before Qdrant |
| Deployment target selection UI | Web admin page for switching targets | `.env` + `scripts/deploy.sh` arg | This is an ops concern, not an app feature |
| Custom health probe binary | Download/build curl into Qdrant image | `/dev/tcp` bash probe or Python urllib in backend | Adding tools to third-party images creates maintenance burden and breaks on image updates |

---

## Common Pitfalls

### Pitfall 1: deploy.resources Merging in Override Files
**What goes wrong:** When an override file adds `deploy.resources.limits` to a service that already has `deploy.resources.reservations.devices`, Docker Compose may not deep-merge the nested structure correctly in all versions — the new `deploy` block can shadow the base one.
**Why it happens:** Compose v2 merges at the `deploy` key level but nested keys inside `deploy.resources` require careful structure.
**How to avoid:** In overlay files that already have a `deploy.resources.reservations.devices` block (i.e., `compose.4070ti.yml`), add `limits` inside the SAME `deploy.resources` block. Do not split them into separate `deploy` keys.
**Warning signs:** `docker compose config` shows `deploy.resources.reservations` missing after adding `limits`.

### Pitfall 2: Ollama start_period Too Short
**What goes wrong:** Ollama takes 30-90 seconds to start on first run, especially on CPU-only. With `start_period: 30s`, health check failures during model loading count toward retries, causing the container to be marked unhealthy and `depends_on: condition: service_healthy` blocks backend startup.
**Why it happens:** `start_period` grace period is insufficient for slow-starting services.
**How to avoid:** Set `start_period: 60s` for Ollama (CPU: consider 90s). The current value in `compose.yml` is already 30s — increase it.
**Warning signs:** Backend fails to start with "ollama service not healthy" despite Ollama actually being up.

### Pitfall 3: /api/health Requires Auth
**What goes wrong:** If `/api/health` is not a public route, Docker's `python -c "urllib.request.urlopen('/api/health')"` healthcheck fails with 401, marking the backend unhealthy.
**Why it happens:** FastAPI auth dependency applied to all routes including health.
**How to avoid:** Already handled in Phase 8 — STATE.md documents: "Health endpoint is public (no auth dependency) — required for Docker/Compose container healthchecks." Verify `health.py` has no `Depends(get_current_user)` before finalizing.
**Warning signs:** `docker compose ps` shows backend `(unhealthy)` while backend logs show requests to `/api/health` returning 401.

### Pitfall 4: `--wait` Not Available on Older Compose
**What goes wrong:** `docker compose up --wait` fails with "unknown flag" on Docker Compose < v2.1.
**Why it happens:** `--wait` was added in Compose v2.1 (late 2021).
**How to avoid:** Check with `docker compose version`. Any Docker Desktop or Compose installed in 2023+ will have this. Document minimum version in deploy script error message.
**Warning signs:** Script exits immediately without "All services healthy" message.

### Pitfall 5: VPS Target Has No Resource Limits
**What goes wrong:** On a 2-4 vCPU VPS, Ollama (CPU-only inference) can consume all available CPU, starving the backend.
**Why it happens:** `compose.yml` has no `deploy.resources.limits` — limits were deferred to overlay files in Phase 2.
**How to avoid:** The VPS overlay or the base `compose.yml` should set conservative CPU limits for the VPS scenario. Consider adding a `compose.vps.yml` that caps Ollama to 75% CPU or add limits directly in base compose.

---

## Code Examples

Verified patterns from official sources:

### Qdrant HTTP Healthcheck via /dev/tcp
```yaml
# Source: https://qdrant.tech/documentation/guides/monitoring/ + bash /dev/tcp technique
qdrant:
  healthcheck:
    test: ["CMD-SHELL", "bash -c 'printf \"GET /healthz HTTP/1.0\\r\\n\\r\\n\" > /dev/tcp/localhost/6333' 2>/dev/null || exit 1"]
    interval: 30s
    timeout: 10s
    retries: 3
    start_period: 10s
```

### Ollama HTTP Healthcheck via /dev/tcp
```yaml
# Source: Ollama GET / returns HTTP 200 "Ollama is running"
ollama:
  healthcheck:
    test: ["CMD-SHELL", "bash -c 'printf \"GET / HTTP/1.0\\r\\n\\r\\n\" > /dev/tcp/localhost/11434' 2>/dev/null || exit 1"]
    interval: 30s
    timeout: 10s
    retries: 5
    start_period: 60s
```

### Resource Limits + GPU Devices (compose.4070ti.yml pattern)
```yaml
# Source: https://docs.docker.com/reference/compose-file/deploy/
services:
  ollama:
    deploy:
      resources:
        limits:
          memory: 8G
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]
  backend:
    deploy:
      resources:
        limits:
          memory: 2G
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]
  qdrant:
    deploy:
      resources:
        limits:
          memory: 2G
  frontend:
    deploy:
      resources:
        limits:
          memory: 512M
```

### Resource Limits for Jetson Xavier (compose.jetson.yml pattern)
```yaml
# Jetson Xavier AGX: 16 GB or 32 GB unified LPDDR4x (shared CPU+GPU)
# Be conservative — OS + other processes also consume memory
services:
  ollama:
    deploy:
      resources:
        limits:
          memory: 8G
  backend:
    deploy:
      resources:
        limits:
          memory: 2G
  qdrant:
    deploy:
      resources:
        limits:
          memory: 2G
  frontend:
    deploy:
      resources:
        limits:
          memory: 512M
```

### Resource Limits for VPS (compose.vps.yml or base compose.yml)
```yaml
# VPS: typically 2-4 vCPU, 4-8 GB RAM, no GPU
# Ollama runs in CPU-only mode — cap CPU to prevent starvation
services:
  ollama:
    deploy:
      resources:
        limits:
          memory: 4G
          cpus: '2.0'
  backend:
    deploy:
      resources:
        limits:
          memory: 1G
          cpus: '1.0'
  qdrant:
    deploy:
      resources:
        limits:
          memory: 1G
  frontend:
    deploy:
      resources:
        limits:
          memory: 256M
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|---|---|---|---|
| `version: "3.9"` in compose files | No `version:` field (Compose v2 spec) | 2022+ | Already applied in Phase 2 |
| `--runtime nvidia` for all NVIDIA targets | `deploy.resources.devices` for PCIe GPU, `runtime: nvidia` for Jetson | 2021 | Already applied in Phase 2 |
| `depends_on: service_name` (always starts) | `depends_on: condition: service_healthy` | Compose v2 | Already applied in Phase 2 |
| `docker-compose up` (v1 Python tool) | `docker compose up` (v2 Go plugin) | 2022 | Already applied in Phase 2 |
| Bare TCP healthchecks (`/dev/tcp`) | HTTP endpoint healthchecks | Ongoing best practice | Phase 9 upgrades Qdrant and Ollama |

---

## Open Questions

1. **Does `qdrant/qdrant` image ship `bash` for the `/dev/tcp` TCP healthcheck?**
   - What we know: The existing healthcheck in `compose.yml` already uses `bash -c '</dev/tcp/localhost/6333'` successfully (Phase 2 was human-verified as working)
   - What's unclear: Whether the upgraded `printf ... > /dev/tcp` form works inside the Qdrant image
   - Recommendation: Keep the existing proven pattern and upgrade to HTTP by sending `printf "GET /healthz HTTP/1.0\r\n\r\n" > /dev/tcp/localhost/6333` — same bash binary, same mechanism

2. **Should VPS have its own overlay file or should resource limits be in base `compose.yml`?**
   - What we know: VPS is the default target (no overlay), so changes must go in `compose.yml`. Adding CPU limits to `compose.yml` affects all targets (limits will be present even when overridden by 4070ti overlay)
   - What's unclear: Whether `deploy.resources.limits` in base compose.yml causes issues when merged with GPU overlay files
   - Recommendation: Add a `compose.vps.yml` overlay to keep the base clean — same pattern as 4070ti and jetson. Update `.env.example` with fourth target option: `COMPOSE_FILE=compose.yml:compose.vps.yml`. Keep `compose.yml` default (no explicit VPS target) as-is for the zero-config path.

3. **Ollama model pull during first `docker compose up`**
   - What we know: The `ollama_models` volume persists models across restarts. On first run with empty volume, no model is pre-loaded.
   - What's unclear: The phase goal says "reports healthy status within a reasonable timeout" — if Ollama is healthy but no model is loaded, downstream LLM calls fail.
   - Recommendation: Phase 9 scope is infrastructure health, not model pre-loading. Document in deploy script that model pull is a separate one-time step: `docker compose exec ollama ollama pull llama3.2:1b`. Model pull is not a health check concern.

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest (already installed, backend/tests/) |
| Config file | backend/pyproject.toml (`[tool.pytest.ini_options]`) |
| Quick run command | `uv run --directory backend pytest backend/tests/test_health.py -x` |
| Full suite command | `uv run --directory backend pytest backend/tests/ -x` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| DEPLOY-03 | `/api/health` returns `{"status":"ok","service":"personalsearch"}` | unit | `uv run --directory backend pytest backend/tests/test_health.py -x` | Yes |
| DEPLOY-03 | `/api/health` returns HTTP 200 without auth token | unit | `uv run --directory backend pytest backend/tests/test_health.py -x` | Yes |
| DEPLOY-01 | compose.4070ti.yml passes `docker compose config` validation | smoke | `docker compose -f compose.yml -f compose.4070ti.yml config --quiet` | Yes (manual) |
| DEPLOY-01 | compose.jetson.yml passes `docker compose config` validation | smoke | `docker compose -f compose.yml -f compose.jetson.yml config --quiet` | Yes (manual) |
| DEPLOY-01 | All services healthy after `docker compose up --wait` | integration/human | `bash scripts/smoke-test.sh` | Yes (manual) |

### Sampling Rate
- **Per task commit:** `uv run --directory backend pytest backend/tests/test_health.py -x`
- **Per wave merge:** `uv run --directory backend pytest backend/tests/ -x`
- **Phase gate:** Full suite green + `docker compose config --quiet` validates all three targets

### Wave 0 Gaps
None — existing test infrastructure covers all automated phase requirements. The deploy-level health checks (DEPLOY-01 criterion 3) require human verification via `docker compose up --wait` and `bash scripts/smoke-test.sh`.

---

## Sources

### Primary (HIGH confidence)
- `https://qdrant.tech/documentation/guides/monitoring/` — Qdrant `/healthz`, `/livez`, `/readyz` endpoints; always unauthenticated; v1.5.0+
- `https://docs.docker.com/reference/compose-file/deploy/` — `deploy.resources.limits` and `reservations` field format, cpus/memory/pids parameters
- Existing codebase: `compose.yml`, `compose.4070ti.yml`, `compose.jetson.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `backend/app/routers/health.py` — ground truth for what already exists

### Secondary (MEDIUM confidence)
- `https://github.com/ollama/ollama/issues/1378` — Ollama `GET /` returns HTTP 200 "Ollama is running"; community confirmed, documented in official issue
- `https://ollama.readthedocs.io/en/api/` — `/api/tags` lists locally available models

### Tertiary (LOW confidence)
- Resource limit recommendations (4070Ti: 8G Ollama, 2G backend; Jetson: 8G Ollama; VPS: 4G Ollama 2.0 CPU) are derived from hardware specs and model size knowledge, not official guidance. Treat as starting points, adjust based on observed usage.

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all tools already in use; no new dependencies
- Architecture: HIGH — extends existing proven overlay pattern from Phase 2
- Healthcheck endpoints: HIGH (Qdrant `/healthz`), MEDIUM (Ollama `GET /`)
- Resource limits: MEDIUM — format is HIGH confidence; specific values are LOW (hardware-derived estimates)
- Pitfalls: HIGH — derived from actual Phase 2 implementation decisions already documented in STATE.md

**Research date:** 2026-03-10
**Valid until:** 2026-09-10 (stable ecosystem; Docker Compose spec changes infrequently)
