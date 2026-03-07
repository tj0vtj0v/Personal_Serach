# Phase 2: Docker Foundation - Research

**Researched:** 2026-03-07
**Domain:** Docker Compose multi-service orchestration with GPU passthrough and multi-target hardware profiles
**Confidence:** HIGH (core Docker/GPU patterns verified against official docs; Jetson specifics MEDIUM)

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| INFRA-02 | Docker Compose skeleton with GPU passthrough for all targets (Windows 4070 Ti, Jetson Xavier, VPS) | GPU passthrough syntax verified via official Docker docs; Jetson runtime differences documented; compose profiles + override pattern researched for target switching |
</phase_requirements>

---

## Summary

Phase 2 delivers a working `docker compose up` that starts all four service containers (backend, frontend, Qdrant, Ollama) and allows a developer to switch between three hardware targets (Windows/WSL2 with RTX 4070 Ti, Jetson Xavier, CPU-only VPS) by changing a single config value.

The core technical challenge is GPU passthrough: NVIDIA GPU access in Docker containers requires the NVIDIA Container Toolkit installed on the host and a specific `deploy.resources.reservations.devices` block in compose. This syntax is verified against current official Docker docs. On Jetson Xavier, the GPU access mechanism differs from standard Linux (host libraries are mounted into the container rather than using the standard toolkit path), and a separate `dustynv/ollama` image is needed instead of the standard `ollama/ollama`.

The recommended approach for multi-target support is the **compose override file pattern**: a base `compose.yml` defines all services with CPU-only defaults, and target-specific override files (`compose.4070ti.yml`, `compose.jetson.yml`) add GPU passthrough config. A `.env` file with `COMPOSE_FILE` or a simple shell script selects the target. This is simpler and more explicit than Compose profiles for hardware selection, since profiles are designed for optional services, not resource configuration overrides.

**Primary recommendation:** Base compose file + target-specific override files. Developer switches targets by setting `COMPOSE_FILE=compose.yml:compose.4070ti.yml` in their `.env` file.

---

## Standard Stack

### Core
| Image / Tool | Version | Purpose | Why Standard |
|-------------|---------|---------|--------------|
| `ollama/ollama` | latest | LLM serving container | Official image, NVIDIA GPU auto-detected, models persist via named volume |
| `dustynv/ollama` | latest | LLM serving on Jetson | Official Jetson-optimized Ollama image from NVIDIA's jetson-containers project |
| `qdrant/qdrant` | latest | Vector DB container | Official image, ARM64 supported, REST on 6333, gRPC on 6334 |
| NVIDIA Container Toolkit | 1.18.x | GPU passthrough on Linux/WSL2 | Required host package; configures Docker daemon to expose GPU devices |
| Docker Compose v2 | 2.24+ | Multi-service orchestration | `deploy.resources` GPU syntax requires Compose v2 |

### Supporting
| Tool | Purpose | When to Use |
|------|---------|-------------|
| `node:20-alpine` | Frontend container base | SvelteKit adapter-node requires Node.js runtime (not nginx) |
| `python:3.12-slim` | Backend container base | Slim image keeps backend image small |
| Named Docker volumes | Qdrant storage, Ollama models | Persistent across container restarts |
| Bind mounts | User file drives into backend/indexer | So the indexer can access the host filesystem |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Override file pattern | Compose profiles (`profiles:`) | Profiles control which services start, not resource config (GPU deploy blocks); override files cleanly replace resource sections |
| Override file pattern | Separate full compose files per target | Full duplication — harder to keep in sync when services change |
| `python:3.12-slim` | `python:3.12-alpine` | Alpine has issues with some ML Python packages (musl vs glibc); slim is safer for future ML dependencies |
| `node:20-alpine` | `node:20-slim` | Alpine is smaller and fine for a Node.js server; no native modules needed |

**Installation (host prerequisites for GPU targets):**
```bash
# On the Linux/WSL2 host (not inside container)
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
curl -s -L https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list | \
  sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' | \
  sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list
sudo apt-get update && sudo apt-get install -y nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
```

---

## Architecture Patterns

### Recommended Project Structure
```
/                            # repo root (monorepo)
├── compose.yml              # base: all services, CPU-only defaults, no GPU blocks
├── compose.4070ti.yml       # override: adds GPU deploy blocks for WSL2/Linux target
├── compose.jetson.yml       # override: Jetson GPU runtime + dustynv images
├── .env                     # COMPOSE_FILE=compose.yml:compose.4070ti.yml (gitignored)
├── .env.example             # Template showing all COMPOSE_FILE options
├── backend/
│   ├── Dockerfile
│   └── app/
├── frontend/
│   ├── Dockerfile
│   └── src/
├── docker/
│   ├── qdrant/              # qdrant config yaml if needed
│   └── nginx/               # future: reverse proxy
└── .planning/
```

### Pattern 1: Base Compose + Override Files for Hardware Targets

**What:** A `compose.yml` defines all four services with no GPU-specific config. Target override files add `deploy.resources.reservations.devices` blocks for GPU-capable targets.

**When to use:** Switching between hardware targets (4070 Ti, Jetson, VPS).

**How to activate:**
```bash
# In .env file (one line change to switch targets):
COMPOSE_FILE=compose.yml:compose.4070ti.yml    # Windows/WSL2 RTX 4070 Ti
COMPOSE_FILE=compose.yml:compose.jetson.yml    # Jetson Xavier
COMPOSE_FILE=compose.yml                       # VPS / CPU-only

# Then just:
docker compose up
```

**Base `compose.yml`:**
```yaml
# Source: Docker Compose docs - https://docs.docker.com/compose/how-tos/multiple-compose-files/
services:
  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    ports:
      - "8000:8000"
    environment:
      - PYTHONUNBUFFERED=1
    volumes:
      - /mnt:/mnt:ro          # read-only access to host drives (Linux/WSL2 path)
    depends_on:
      qdrant:
        condition: service_healthy
      ollama:
        condition: service_healthy
    restart: unless-stopped

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    ports:
      - "3000:3000"
    environment:
      - ORIGIN=http://localhost:3000
      - NODE_ENV=production
    depends_on:
      backend:
        condition: service_healthy
    restart: unless-stopped

  qdrant:
    image: qdrant/qdrant:latest
    ports:
      - "6333:6333"
      - "6334:6334"
    volumes:
      - qdrant_data:/qdrant/storage
    healthcheck:
      test: ["CMD-SHELL", "wget --no-verbose --tries=1 --spider http://localhost:6333/healthz || exit 1"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 10s
    restart: unless-stopped

  ollama:
    image: ollama/ollama:latest
    ports:
      - "11434:11434"
    volumes:
      - ollama_models:/root/.ollama
    healthcheck:
      test: ["CMD-SHELL", "wget --no-verbose --tries=1 --spider http://localhost:11434/api/version || exit 1"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 30s
    restart: unless-stopped

volumes:
  qdrant_data:
  ollama_models:

networks:
  default:
    name: personalsearch
```

**`compose.4070ti.yml` (RTX 4070 Ti / WSL2 override):**
```yaml
# Source: https://docs.docker.com/compose/how-tos/gpu-support/
services:
  backend:
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]

  ollama:
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]
```

**`compose.jetson.yml` (Jetson Xavier override):**
```yaml
# Jetson uses dustynv/ollama image and host GPU runtime mount (not standard NVIDIA toolkit)
services:
  ollama:
    image: dustynv/ollama:latest   # Jetson-optimized build from jetson-containers
    runtime: nvidia                 # Jetson uses --runtime nvidia, not deploy.resources
    environment:
      - NVIDIA_VISIBLE_DEVICES=all
      - NVIDIA_DRIVER_CAPABILITIES=all

  backend:
    runtime: nvidia
    environment:
      - NVIDIA_VISIBLE_DEVICES=all
      - NVIDIA_DRIVER_CAPABILITIES=compute,utility
```

### Pattern 2: GPU Deploy Block Syntax (Standard Linux / WSL2)

**What:** The `deploy.resources.reservations.devices` block in a service definition enables GPU access on standard Linux and WSL2 hosts with NVIDIA Container Toolkit installed.

**Critical rule:** `count` and `device_ids` are mutually exclusive. `capabilities: [gpu]` is mandatory — omitting it causes an error.

```yaml
# Source: https://docs.docker.com/compose/how-tos/gpu-support/
deploy:
  resources:
    reservations:
      devices:
        - driver: nvidia
          count: all          # OR count: 1 OR device_ids: ['0']
          capabilities: [gpu] # REQUIRED — omitting this causes deployment error
```

### Pattern 3: Healthchecks with `depends_on: condition: service_healthy`

**What:** Each service defines a `healthcheck:` block. Dependent services use `condition: service_healthy` in `depends_on`. This replaces fragile `sleep`-based startup scripts.

**Critical rule:** A service cannot use `condition: service_healthy` in `depends_on` unless that service defines a `healthcheck:`. Compose raises an explicit error if the healthcheck is missing.

**Alpine image note:** Alpine images include `wget` by default but not `curl`. Use `wget --spider` for healthchecks in Alpine-based images. Debian/slim images have neither by default — either add curl in the Dockerfile or use a language-native check.

```yaml
# Source: https://docs.docker.com/compose/how-tos/startup-order/
healthcheck:
  test: ["CMD-SHELL", "wget --no-verbose --tries=1 --spider http://localhost:PORT/health || exit 1"]
  interval: 30s
  timeout: 10s
  retries: 3
  start_period: 15s   # grace period before failures count — critical for slow-starting services
```

### Pattern 4: SvelteKit adapter-node in Docker

**What:** The frontend uses `@sveltejs/adapter-node` (already configured in `svelte.config.js`). This produces a Node.js server in `build/` — NOT static files. The container must run Node.js, not nginx.

**Why this matters:** A common mistake is serving the adapter-node output with nginx. The adapter-node build (`node build`) is a full server-side Node.js process that handles routing, SSR, and API proxying. Using nginx would skip the SvelteKit server entirely.

**Environment variables required in production container:**
- `ORIGIN` — must match the URL users access the app from (prevents CSRF errors with form actions)
- `NODE_ENV=production`
- `PORT` — defaults to 3000

```dockerfile
# frontend/Dockerfile
# Source: https://svelte.dev/docs/kit/adapter-node
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build
RUN npm prune --production

FROM node:20-alpine
WORKDIR /app
COPY --from=builder /app/build ./build/
COPY --from=builder /app/node_modules ./node_modules/
COPY package.json .
EXPOSE 3000
ENV NODE_ENV=production
CMD ["node", "build"]
```

**`frontend/.dockerignore`:**
```
node_modules
build
.svelte-kit
.env*
Dockerfile
.dockerignore
```

### Pattern 5: Backend Dockerfile with uv

**What:** The backend uses `uv` for dependency management (established in Phase 1). The Dockerfile must install uv and use `uv sync` to install dependencies into a venv, then copy the venv to the runtime stage.

```dockerfile
# backend/Dockerfile
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv
WORKDIR /app
ENV UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
RUN uv sync --no-dev --locked --no-editable --no-install-project
COPY app/ ./app/
RUN uv sync --no-dev --locked --no-editable

FROM python:3.12-slim
WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/app /app/app
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

**Note:** Backend healthcheck uses Python's built-in `urllib` — no curl/wget needed, works on slim images.

### Anti-Patterns to Avoid

- **Using `nginx` to serve adapter-node output:** The adapter-node build is a Node.js server. nginx would serve the raw JS files as static downloads, not execute them.
- **Installing NVIDIA drivers inside WSL2:** CUDA is exposed through the Windows host driver; installing Linux NVIDIA drivers inside WSL2 breaks it. Only install the Container Toolkit.
- **Using `condition: service_started` when a healthcheck exists:** Always use `service_healthy` when a healthcheck is defined, or startup races will cause intermittent failures.
- **Omitting `start_period` from Ollama/Qdrant healthchecks:** Qdrant and Ollama take 10-30 seconds to initialize. Without `start_period`, Docker marks them unhealthy before they finish booting.
- **Using Compose profiles for GPU selection:** Profiles control which services start, not which resource configuration is applied. They cannot add/remove `deploy.resources` blocks. Override files are the correct mechanism.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| LLM model management | Custom model downloader | `ollama pull` via `docker exec` or Ollama REST API at startup | Ollama handles model storage, quantization selection, and GPU loading |
| Startup ordering | `sleep 10` bash scripts | `depends_on: condition: service_healthy` | Sleep is unreliable; health conditions are deterministic |
| GPU detection in compose | Conditional YAML logic | Override file pattern per target | Compose YAML has no conditionals; override files are the designed solution |
| Service discovery | Custom DNS or IP config | Docker's default bridge network (service name = hostname) | Services reach each other by name on the same network automatically |

**Key insight:** Docker Compose's networking model means `backend` can reach `qdrant` at `http://qdrant:6333` and `ollama` at `http://ollama:11434` without any configuration. Do not hardcode IP addresses.

---

## Common Pitfalls

### Pitfall 1: CORS Origin Mismatch in Production Container

**What goes wrong:** Frontend makes API requests that are blocked by the browser, even though they worked in dev. Or SvelteKit form actions return "Cross-site POST form submissions are forbidden."

**Why it happens:** In dev, Vite's proxy (`/api -> localhost:8000`) handled CORS. In the container, the frontend and backend are different services on the internal network. The backend's `CORSMiddleware` is pinned to `localhost:5173` (Phase 1 decision). The frontend's `ORIGIN` env var may not match what the browser sends.

**How to avoid:**
1. Update `CORSMiddleware` in `backend/app/main.py` to also allow the production origin (e.g., `http://localhost:3000`).
2. Set `ORIGIN=http://localhost:3000` in the frontend container's environment.
3. The frontend container should NOT proxy `/api` — it must make requests to `http://backend:8000/api` via server-side fetching, or the compose network routes direct frontend-to-backend calls.

**Warning signs:** Browser console shows CORS errors on non-GET requests in the Dockerized app but not in dev.

### Pitfall 2: WSL2 GPU Passthrough — Do Not Install Linux NVIDIA Drivers

**What goes wrong:** Developer installs NVIDIA Linux drivers inside WSL2 following standard Linux instructions. GPU stops working in containers.

**Why it happens:** Windows installs a CUDA stub (`libcuda.so`) inside WSL2 from the Windows host driver. Installing Linux NVIDIA drivers overwrites this stub and breaks the passthrough.

**How to avoid:** On WSL2, only install `nvidia-container-toolkit` (no driver package). Verify with `nvidia-smi` from within WSL2 before proceeding.

**Warning signs:** `nvidia-smi` works on Windows but fails or shows wrong driver version inside WSL2 after driver installation.

### Pitfall 3: Jetson Xavier Uses Different GPU Runtime

**What goes wrong:** Copying the `deploy.resources.reservations.devices` block from the Linux compose override to a Jetson Xavier deployment. Containers start but GPU is not accessible.

**Why it happens:** Jetson's NVIDIA Container Runtime works differently — it mounts host GPU libraries into containers via a plugin system (`--runtime nvidia` flag), rather than the standard NVIDIA Container Toolkit device-based passthrough. The `deploy.resources.devices` syntax targets the standard toolkit.

**How to avoid:** Use `runtime: nvidia` and `NVIDIA_VISIBLE_DEVICES=all` environment variables in the Jetson override file. Use `dustynv/ollama` (Jetson-optimized) instead of `ollama/ollama`.

**Warning signs:** Ollama logs show "no CUDA devices found" on Jetson; or `docker run --gpus all` works but compose GPU config doesn't.

### Pitfall 4: Ollama Model Volume Not Persisted

**What goes wrong:** Every `docker compose down` loses downloaded Ollama models, requiring re-download on next `up`.

**Why it happens:** `/root/.ollama` inside the Ollama container is not mounted to a named volume or bind mount.

**How to avoid:** Always mount `ollama_models:/root/.ollama` as a named volume in compose. Named volumes persist across `down` unless `docker compose down -v` is explicitly used.

### Pitfall 5: `count` and `device_ids` Both Specified

**What goes wrong:** Compose errors on `docker compose up` with a config validation failure.

**Why it happens:** `count` and `device_ids` are mutually exclusive in the `devices` block. Specifying both is an error.

**How to avoid:** Use `count: all` for all GPUs, `count: 1` for one GPU, OR `device_ids: ['0']` for a specific GPU. Never both.

---

## Code Examples

Verified patterns from official sources:

### GPU Device Block (verified against Docker docs)
```yaml
# Source: https://docs.docker.com/compose/how-tos/gpu-support/
deploy:
  resources:
    reservations:
      devices:
        - driver: nvidia
          count: all
          capabilities: [gpu]
```

### Jetson Runtime Block (verified against NVIDIA Jetson Container Wiki)
```yaml
# Source: https://nvidia.github.io/container-wiki/toolkit/jetson.html
runtime: nvidia
environment:
  - NVIDIA_VISIBLE_DEVICES=all
  - NVIDIA_DRIVER_CAPABILITIES=all
```

### `depends_on` with Healthcheck (verified against Docker docs)
```yaml
# Source: https://docs.docker.com/compose/how-tos/startup-order/
depends_on:
  qdrant:
    condition: service_healthy
  ollama:
    condition: service_healthy
```

### COMPOSE_FILE Environment Variable
```bash
# In .env (selects target with a single value change)
# Source: https://docs.docker.com/compose/how-tos/environment-variables/envvars/
COMPOSE_FILE=compose.yml:compose.4070ti.yml
```

### Ollama Health Check via wget (Alpine-compatible)
```yaml
healthcheck:
  test: ["CMD-SHELL", "wget --no-verbose --tries=1 --spider http://localhost:11434/api/version || exit 1"]
  interval: 30s
  timeout: 10s
  retries: 3
  start_period: 30s
```

### Backend Python Health Check (no curl/wget needed)
```yaml
# Works on slim images — Python stdlib only
healthcheck:
  test: ["CMD-SHELL", "python -c \"import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')\""]
  interval: 30s
  timeout: 10s
  retries: 3
  start_period: 15s
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `--runtime=nvidia` in compose | `deploy.resources.reservations.devices` | Docker Compose v2 | New syntax is standard; old syntax still works but deprecated for compose v2 |
| `version: '3.8'` header in compose.yml | No `version:` field (obsolete) | Compose spec 2023 | The `version:` top-level key is ignored in Compose v2; omit it |
| `docker-compose` (v1, Python) | `docker compose` (v2, Go plugin) | 2023 | v1 is EOL; all commands use `docker compose` (space, not hyphen) |
| Wait scripts (`wait-for-it.sh`) | `depends_on: condition: service_healthy` | Compose v2 | Native health conditions replace shell scripts |

**Deprecated/outdated:**
- `version: '3.x'` in compose.yml: Obsolete — Compose v2 ignores this field. Do not include it.
- `docker-compose` (hyphen) CLI: EOL since July 2023. Use `docker compose` (space).
- `--runtime nvidia` in compose deploy blocks: Works on Jetson via daemon config, but for standard Linux/WSL2 use the `deploy.resources.devices` approach.

---

## Open Questions

1. **CORS allowed origins in production**
   - What we know: `CORSMiddleware` is pinned to `http://localhost:5173` (Phase 1 decision). The frontend will run on port 3000 in Docker.
   - What's unclear: Whether the planner should update `CORSMiddleware` in this phase or defer to Phase 7/8.
   - Recommendation: Update `allow_origins` to include `http://localhost:3000` in this phase since it's a Docker-layer concern. Keep `localhost:5173` for dev.

2. **Bind mount paths for user file drives**
   - What we know: The backend/indexer needs read access to user drives. On WSL2, Windows drives appear at `/mnt/c`, `/mnt/d` etc.
   - What's unclear: The exact drives to mount are user-specific. The VPS target has no external drives.
   - Recommendation: Make drive paths a `.env` variable (e.g., `DATA_MOUNT=/mnt`) and mount it as read-only. Document in `.env.example`.

3. **Jetson Xavier JetPack version compatibility**
   - What we know: `dustynv/ollama` works on JetPack 5.x and 6.x. Qdrant supports ARM64.
   - What's unclear: Whether the current `dustynv/ollama` tag works for the user's specific JetPack version.
   - Recommendation: Document the JetPack version requirement in the Jetson override file as a comment. Use `dustynv/ollama:latest` with a note to verify against the actual JetPack version.

4. **Frontend-to-backend API calls in Docker**
   - What we know: In dev, Vite proxies `/api -> localhost:8000`. In Docker, the frontend container and backend container are on the same compose network.
   - What's unclear: Whether the frontend should call `http://backend:8000/api` (server-side, inside Docker network) or `http://localhost:8000/api` (client-side, via port mapping).
   - Recommendation: For the skeleton phase, use server-side `fetch` to `http://backend:8000/api` for SSR routes, and expose backend port 8000 so browser-side JS can also reach it directly at `http://localhost:8000/api`. This matches the current Vite proxy behavior from the browser's perspective.

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 9.x (backend); no frontend test framework yet |
| Config file | `backend/pyproject.toml` (`[tool.pytest.ini_options]`) |
| Quick run command | `uv run --directory backend pytest tests/ -x -q` |
| Full suite command | `uv run --directory backend pytest tests/` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| INFRA-02 | `docker compose up` starts all 4 containers | smoke | `docker compose up -d && docker compose ps` (all 4 running) | ❌ Wave 0 |
| INFRA-02 | All containers communicate on internal network | smoke | `docker compose exec backend wget -qO- http://qdrant:6333/healthz` | ❌ Wave 0 |
| INFRA-02 | GPU passthrough works (4070 Ti target) | smoke | `docker compose -f compose.yml -f compose.4070ti.yml exec ollama nvidia-smi` | ❌ Wave 0 |
| INFRA-02 | Target switch works (single config change) | manual | Change `COMPOSE_FILE` in `.env`, verify `docker compose ps` shows correct images | manual-only |
| INFRA-02 | `backend` healthcheck passes | smoke | `docker compose ps backend` shows `(healthy)` | ❌ Wave 0 |
| INFRA-02 | `qdrant` healthcheck passes | smoke | `docker compose ps qdrant` shows `(healthy)` | ❌ Wave 0 |
| INFRA-02 | `ollama` healthcheck passes | smoke | `docker compose ps ollama` shows `(healthy)` | ❌ Wave 0 |
| INFRA-02 | `frontend` container serves HTTP 200 | smoke | `docker compose exec frontend wget -qO- http://localhost:3000` returns HTML | ❌ Wave 0 |

**Note:** Docker compose smoke tests are not pytest tests. They are shell commands that verify container state. The planner should document these as a verification checklist, not a pytest suite.

### Sampling Rate
- **Per task commit:** `uv run --directory backend pytest tests/ -x -q` (backend unit tests, fast)
- **Per wave merge:** `docker compose up -d && docker compose ps` (verify all containers healthy)
- **Phase gate:** All 8 smoke checks above pass before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `backend/tests/test_health.py` — covers the health endpoint unit test (likely already exists from Phase 1, verify)
- [ ] Docker smoke test script or Makefile target — covers INFRA-02 container smoke checks
- [ ] `.env.example` — documents `COMPOSE_FILE` options for each target

*(Backend unit tests from Phase 1 should already cover the FastAPI health endpoint. New gaps are Docker-layer smoke checks.)*

---

## Sources

### Primary (HIGH confidence)
- [Docker GPU Support docs](https://docs.docker.com/compose/how-tos/gpu-support/) — `deploy.resources.reservations.devices` syntax verified
- [Docker Compose Profiles docs](https://docs.docker.com/compose/how-tos/profiles/) — `COMPOSE_PROFILES` and `profiles:` attribute syntax
- [Docker Multiple Compose Files docs](https://docs.docker.com/compose/how-tos/multiple-compose-files/) — override file pattern
- [SvelteKit adapter-node docs](https://svelte.dev/docs/kit/adapter-node) — `ORIGIN`, `PORT`, `node build` CMD
- [NVIDIA Container Toolkit install guide](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) — `nvidia-ctk runtime configure` command
- [Qdrant installation docs](https://qdrant.tech/documentation/guides/installation/) — image, ports, volumes

### Secondary (MEDIUM confidence)
- [NVIDIA Jetson Container Runtime wiki](https://nvidia.github.io/container-wiki/toolkit/jetson.html) — Jetson runtime differences (`--runtime nvidia`, library mount mechanism)
- [dustynv/ollama Docker Hub](https://hub.docker.com/r/dustynv/ollama) — Jetson-optimized Ollama image
- [Ollama Docker docs](https://docs.ollama.com/docker) — `ollama/ollama` image, `--gpus=all` flag
- [uv Docker multi-stage build pattern](https://digon.io/en/blog/2025_07_28_python_docker_images_with_uv) — `uv sync --no-dev --locked` in builder stage

### Tertiary (LOW confidence)
- WebSearch results re: Jetson Xavier + JetPack version compatibility with specific Ollama versions — unverified, needs testing on actual hardware

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all images and their configs verified against official docs
- GPU passthrough syntax (Linux/WSL2): HIGH — verified via Docker official docs
- GPU passthrough (Jetson Xavier): MEDIUM — architecture verified, specific JetPack version compatibility unverified
- Architecture patterns (override files, healthchecks): HIGH — verified via Docker docs
- SvelteKit adapter-node Docker: HIGH — verified via official SvelteKit docs and community gists
- uv Dockerfile pattern: MEDIUM — verified via community blog, consistent with uv official docs approach

**Research date:** 2026-03-07
**Valid until:** 2026-09-07 (stable Docker/GPU APIs; Jetson specifics may change with JetPack releases)
