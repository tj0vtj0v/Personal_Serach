# Roadmap: PersonalSearch

## Overview

This roadmap delivers the infrastructure-first MVP for PersonalSearch: a fully scaffolded, containerized, and deployable foundation with file crawling, a web UI shell, and authentication. No text extraction, OCR, or actual search in v1 -- those build on this foundation in v2. The phases progress from project skeleton through core infrastructure layers (schema, abstractions, hardware), then to the crawling pipeline, web interface, auth, and finally deployment hardening.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Project Scaffolding** - Python/FastAPI backend and SvelteKit frontend monorepo structure (completed 2026-03-07)
- [x] **Phase 2: Docker Foundation** - Docker Compose skeleton with GPU passthrough for all hardware targets (completed 2026-03-07)
- [x] **Phase 3: Metadata Schema** - SQLite database with files, chunks, index_runs tables and model version tracking (completed 2026-03-08)
- [x] **Phase 4: Provider Abstractions** - Swappable interfaces for embedding, LLM, and vector DB backends (completed 2026-03-08)
- [x] **Phase 5: Hardware Profiles** - Auto-detection of GPU/VRAM/CPU and hardware-adaptive model selection (completed 2026-03-08)
- [ ] **Phase 6: File Crawling** - Recursive file discovery with smart exclusions, change detection, and cleanup
- [x] **Phase 7: Web UI Shell** - SvelteKit search interface with all display components wired to stub data (completed 2026-03-09)
- [x] **Phase 8: Authentication** - JWT-based auth with login/logout and session persistence (completed 2026-03-10)
- [x] **Phase 9: Deployment Configs** - Per-target Docker Compose configurations and health check endpoints (completed 2026-03-10)

## Phase Details

### Phase 1: Project Scaffolding
**Goal**: A runnable monorepo with FastAPI backend serving a hello-world endpoint and SvelteKit frontend rendering a blank page, both launchable with a single command
**Depends on**: Nothing (first phase)
**Requirements**: INFRA-01
**Success Criteria** (what must be TRUE):
  1. Running `uvicorn` starts the FastAPI backend and responds to a health check at `/api/health`
  2. Running `npm run dev` starts the SvelteKit frontend and renders a page in the browser
  3. The monorepo has a clear directory structure separating backend, frontend, and shared config
  4. A developer can clone the repo, install dependencies, and run both services within 5 minutes following the README
**Plans**: 2 plans

Plans:
- [ ] 01-01-PLAN.md — uv workspace root + FastAPI backend with health endpoint and pytest suite
- [ ] 01-02-PLAN.md — SvelteKit frontend with TailwindCSS v4, Vite /api proxy, and root concurrently dev script

### Phase 2: Docker Foundation
**Goal**: All services (backend, frontend, Qdrant, Ollama) run in Docker containers with GPU passthrough working on all three hardware targets
**Depends on**: Phase 1
**Requirements**: INFRA-02
**Success Criteria** (what must be TRUE):
  1. `docker compose up` starts all four containers (backend, frontend, Qdrant, Ollama) and they communicate over the internal network
  2. GPU passthrough works in the Docker Compose config (NVIDIA runtime configured for Linux/WSL2)
  3. Container definitions exist for Windows (4070 Ti), Jetson Xavier, and VPS targets (selectable via profile or override file)
  4. A developer can switch between hardware targets by changing a single config value or compose file
**Plans**: 2 plans

Plans:
- [ ] 02-01-PLAN.md — Backend/frontend Dockerfiles, base compose.yml with four services and healthchecks, smoke-test script
- [ ] 02-02-PLAN.md — GPU override files (compose.4070ti.yml, compose.jetson.yml), .env target setup, human-verify checkpoint

### Phase 3: Metadata Schema
**Goal**: A versioned SQLite database reliably tracks file metadata, chunk references, and indexing runs with embedding model version awareness
**Depends on**: Phase 1
**Requirements**: INFRA-03, INFRA-06
**Success Criteria** (what must be TRUE):
  1. SQLite database creates tables for files (path, hash, mtime, size), chunks (file_id, embedding_model, vector_id), and index_runs (timestamp, status, stats)
  2. The schema includes an embedding_model_version field that records which model produced each chunk's embedding
  3. On application startup, a mismatch check compares the current embedding model version against stored chunk versions and logs a clear warning if they differ
  4. Database migrations are handled cleanly (schema versioning via Alembic or equivalent)
**Plans**: 2 plans

Plans:
- [ ] 03-01-PLAN.md — SQLAlchemy 2.0 ORM models (File, Chunk, IndexRun), engine/session factory, Alembic migration, schema tests
- [ ] 03-02-PLAN.md — Embedding model version mismatch check + FastAPI lifespan wiring

### Phase 4: Provider Abstractions
**Goal**: Embedding, LLM, and vector DB backends are accessed through abstract interfaces, making any backend swappable without changing calling code
**Depends on**: Phase 1
**Requirements**: INFRA-04
**Success Criteria** (what must be TRUE):
  1. An `EmbeddingProvider` interface exists with at least one concrete implementation (e.g., sentence-transformers) and a mock for testing
  2. An `LLMProvider` interface exists with at least one concrete implementation (e.g., Ollama) and a mock for testing
  3. A `VectorDBProvider` interface exists with at least one concrete implementation (e.g., Qdrant) and a mock for testing
  4. Swapping a provider requires changing only configuration, not application code -- demonstrated by running tests against both real and mock implementations
**Plans**: 2 plans

Plans:
- [ ] 04-01-PLAN.md — Install libraries, define Protocol interfaces in base.py, write failing tests (RED phase)
- [ ] 04-02-PLAN.md — Implement all concrete providers, mocks, and factory module (GREEN phase)

### Phase 5: Hardware Profiles
**Goal**: The system auto-detects available hardware and selects appropriate model sizes and resource limits without manual configuration
**Depends on**: Phase 4
**Requirements**: INFRA-05, DEPLOY-02
**Success Criteria** (what must be TRUE):
  1. On startup, the system detects GPU type, available VRAM, and CPU core count and logs the detected hardware profile
  2. Predefined hardware profiles exist for RTX 4070 Ti (12GB), Jetson Xavier, and CPU-only VPS
  3. The detected profile automatically selects appropriate embedding model size and LLM model size (e.g., larger models for 4070 Ti, smaller for Xavier)
  4. A user can override the auto-detected profile via configuration file
**Plans**: 2 plans

Plans:
- [ ] 05-01-PLAN.md — Install nvidia-ml-py + psutil, write 8 RED-phase test stubs for hardware detection
- [ ] 05-02-PLAN.md — Implement hardware.py (GREEN), fix version_check.py pitfall, add EMBEDDING_MODEL passthrough to factory.py, wire into main.py lifespan

### Phase 6: File Crawling
**Goal**: The system discovers, tracks, and incrementally updates a catalog of all files across configured drives, with smart exclusions and cleanup of deleted files
**Depends on**: Phase 3
**Requirements**: CRAWL-01, CRAWL-02, CRAWL-03, CRAWL-04
**Success Criteria** (what must be TRUE):
  1. Given a list of configured paths, the crawler recursively discovers all files and records them in the metadata DB with path, content hash, mtime, and size
  2. Files matching exclusion patterns (.git, __pycache__, node_modules, IDE configs, build artifacts) are skipped and never appear in the database
  3. On a second crawl run, only new or modified files (detected via content hash + mtime comparison) are flagged for re-processing -- unchanged files are skipped
  4. Files that no longer exist on disk are detected and their corresponding metadata and chunk records are removed from the database
  5. A crawl run creates an index_runs record with timestamp, file counts (new, modified, deleted, unchanged), and completion status
**Plans**: 3 plans

Plans:
- [ ] 06-01-PLAN.md — RED phase: test package scaffold (conftest, file_tree fixture) + 13 failing test stubs for config/scanner/service
- [ ] 06-02-PLAN.md — GREEN phase (CRAWL-01, CRAWL-02): implement CrawlConfig + FileScanner with Path.walk() and fnmatch exclusion pruning
- [ ] 06-03-PLAN.md — GREEN phase (CRAWL-03, CRAWL-04): implement CrawlService (upsert, delete, IndexRun) + POST /api/crawl endpoint wiring

### Phase 7: Web UI Shell
**Goal**: A complete SvelteKit search interface exists with all v1 display components rendered using stub/mock data, ready to be wired to real backend APIs in v2
**Depends on**: Phase 1
**Requirements**: UI-01, UI-02, UI-03, UI-04, UI-05, UI-06
**Success Criteria** (what must be TRUE):
  1. The UI renders a search bar, a results panel with file entries, and an answer display area -- all populated with realistic stub data
  2. Filter controls for folder path, file type, and date range are visible and interactive (filtering stub results)
  3. Image thumbnails display inline within stub search results
  4. A streaming text animation simulates SSE-based LLM response delivery in the answer area
  5. Source file paths are displayed with each result and are copyable to clipboard
  6. The dual-perspective answer layout shows two side-by-side answer panels with different stub content
**Plans**: 3 plans

Plans:
- [ ] 07-01-PLAN.md — Test infrastructure (vitest + @testing-library/svelte), stub-data.ts, and RED test stubs for all 6 UI requirements
- [ ] 07-02-PLAN.md — Implement SearchBar, FilterPanel, ResultCard, ResultsList (UI-01, UI-02, UI-03, UI-05 GREEN)
- [ ] 07-03-PLAN.md — Implement AnswerPanel + DualAnswerLayout, assemble root page, human-verify checkpoint (UI-04, UI-06 GREEN)

### Phase 8: Authentication
**Goal**: Users must authenticate to access the application, with persistent sessions and configurable accounts
**Depends on**: Phase 1, Phase 7
**Requirements**: AUTH-01, AUTH-02
**Success Criteria** (what must be TRUE):
  1. Unauthenticated requests to the API and UI are redirected to a login page
  2. A user can log in with configured credentials and receive a JWT token
  3. The session persists across browser refreshes and tab closures (token stored in httpOnly cookie or localStorage)
  4. A user can log out, which invalidates their session and returns them to the login page
**Plans**: 2 plans

Plans:
- [ ] 08-01-PLAN.md — Install PyJWT + pwdlib, backend auth module (config/jwt/password/dependencies), auth router (login/logout), protect existing routes (AUTH-01)
- [ ] 08-02-PLAN.md — SvelteKit hooks.server.ts sequence(), login page + form action, human-verify checkpoint (AUTH-02)

### Phase 9: Deployment Configs
**Goal**: Production-ready Docker Compose configurations exist for each hardware target with health monitoring for all services
**Depends on**: Phase 2, Phase 5
**Requirements**: DEPLOY-01, DEPLOY-03
**Success Criteria** (what must be TRUE):
  1. Separate Docker Compose configurations (or override files) exist for Windows (4070 Ti), Jetson Xavier, and VPS -- each with target-appropriate resource limits and GPU settings
  2. Health check endpoints exist for the API server (`/api/health`), Qdrant (native health endpoint), and Ollama (model availability check)
  3. `docker compose up` on any target starts all services and reports healthy status within a reasonable timeout
  4. A deployment target can be selected and launched with a single command or script
**Plans**: 2 plans

Plans:
- [ ] 09-01-PLAN.md — HTTP healthchecks for Qdrant/Ollama, resource limits in GPU overlay files, public health test
- [ ] 09-02-PLAN.md — VPS overlay, .env.example update, scripts/deploy.sh single-command launcher

## Progress

**Execution Order:**
Phases execute in numeric order: 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 7 -> 8 -> 9

Note: Phases 3, 4, and 7 only depend on Phase 1, so they could execute in parallel with Phase 2. The linear order above is the recommended sequence.

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Project Scaffolding | 2/2 | Complete    | 2026-03-07 |
| 2. Docker Foundation | 2/2 | Complete   | 2026-03-07 |
| 3. Metadata Schema | 2/2 | Complete   | 2026-03-08 |
| 4. Provider Abstractions | 2/2 | Complete   | 2026-03-08 |
| 5. Hardware Profiles | 2/2 | Complete   | 2026-03-08 |
| 6. File Crawling | 2/3 | In Progress|  |
| 7. Web UI Shell | 3/3 | Complete   | 2026-03-09 |
| 8. Authentication | 2/2 | Complete   | 2026-03-10 |
| 9. Deployment Configs | 2/2 | Complete   | 2026-03-10 |
