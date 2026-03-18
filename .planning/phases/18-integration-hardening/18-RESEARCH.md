# Phase 18: Integration & Hardening - Research

**Researched:** 2026-03-18
**Domain:** End-to-end system validation, deployment hardening, Jetson ARM64 compatibility
**Confidence:** HIGH (all findings derived from direct codebase inspection)

---

## Summary

Phase 18 is a validation-only phase: no new product requirements, no new feature code. Every plan in this phase either (a) verifies an existing requirement passes its acceptance criteria end-to-end on real hardware, (b) fixes integration gaps discovered during that verification, or (c) hardens deployment configuration for the Jetson Xavier ARM64 target.

The codebase has three categories of outstanding risk entering this phase. First, the Jetson Xavier deployment has never been tested with the full v2.0 stack — Phase 9 wrote the compose file and ARM64 comments but the heavy ML dependencies (Surya OCR, fastembed/ONNX, insightface) were added in Phases 11–15 and have not been validated on JetPack. Second, `stub-data.ts` still exists in the frontend even though the components no longer import it; it should be deleted to close EXTR-08's video-frame face gap documentation. Third, there is a documented deferral (video-keyframe face detection, `TODO(EXTR-08)`) that needs an explicit sign-off decision: either implement it now or document it as a known gap with rationale in REQUIREMENTS.md.

**Primary recommendation:** Structure Phase 18 as three sequential plans — (1) stub cleanup and acceptance criteria audit, (2) Windows RTX 4070 Ti end-to-end smoke run with real documents, (3) Jetson Xavier deployment and ARM64 wheel validation.

---

## Standard Stack

### Core (already in pyproject.toml — no new deps expected)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| pytest | >=9.0.2 | Python test runner | Project convention established Phase 10 |
| vitest | ^4.0.18 | Frontend unit test runner | Project convention established Phase 13 |
| @testing-library/svelte | ^5.3.1 | Svelte component tests | Project convention established Phase 13 |
| docker compose | v2.x | Deployment vehicle | Already in use across all targets |
| uv | latest | Python package manager / lockfile | Already in Dockerfile |

### Supporting (already present, needed for validation scripts)

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| httpx | (transitive dep) | HTTP calls in smoke tests | Validation scripts calling live API |
| pytest-asyncio | (if needed) | Async fixtures | Only if adding integration-style tests |

### Alternatives Considered

None — this phase adds no new dependencies. All tooling is inherited.

**Installation:** None required.

---

## Architecture Patterns

### Recommended Validation Structure

```
scripts/
├── smoke-test.sh           # existing Phase 2 smoke test (containers healthy)
├── e2e-smoke.sh            # NEW: Phase 18 acceptance criteria smoke test
└── jetson-preflight.sh     # NEW: ARM64 wheel + OOM check script

.planning/phases/18-integration-hardening/
├── 18-RESEARCH.md          # this file
├── 18-01-PLAN.md           # Stub cleanup + acceptance criteria audit
├── 18-02-PLAN.md           # Windows RTX 4070 Ti end-to-end smoke run
└── 18-03-PLAN.md           # Jetson Xavier deployment + ARM64 hardening
```

### Pattern 1: Acceptance Criteria Checklist Script

**What:** A bash or Python script that calls every live API endpoint and asserts non-stub, non-empty, real responses.
**When to use:** Plan 18-02 (Windows smoke), Plan 18-03 (Jetson smoke).
**Example:**

```bash
# scripts/e2e-smoke.sh — called after docker compose up -d on target hardware
# Requires: AUTH cookie obtained via POST /api/auth/login
TOKEN=$(curl -s -c /tmp/jar -X POST http://localhost:8000/api/auth/login \
  -d "username=admin&password=$ADMIN_PASSWORD" | grep -o '"access_token":"[^"]*"' | cut -d'"' -f4)

# Text search returns real results
HITS=$(curl -s -b /tmp/jar -X POST http://localhost:8000/api/search \
  -H "Content-Type: application/json" \
  -d '{"query":"test document"}' | python3 -c "import json,sys; d=json.load(sys.stdin); print(len(d.get('hits',[])))")
[ "$HITS" -gt 0 ] && echo "PASS: text search" || echo "FAIL: text search returned 0 hits"

# Image search returns real results
# Face search returns real results
# etc.
```

### Pattern 2: Requirement Coverage Matrix

**What:** A markdown table mapping all 46 requirements to their verification method (automated test, manual smoke, or documented known-gap).
**When to use:** Plan 18-01 (audit) — drives what actually needs testing.

### Pattern 3: Jetson ARM64 Wheel Substitution

**What:** The Jetson backend Docker image must substitute CPU ONNX and insightface wheels for the NVIDIA PyPI packages that don't exist on ARM64.
**When to use:** Plan 18-03.
**Known substitutions required (from STATE.md blockers):**

```
# PyPI has no onnxruntime-gpu for ARM64 Jetson
# → use onnxruntime (CPU) instead

# Surya OCR requires PyTorch — must install from NVIDIA L4T index, not PyPI
# URL pattern: https://developer.download.nvidia.com/compute/redist/jp/v<JetPack_major_minor>/pytorch/

# insightface==0.2.1 uses buffalo_sc (CPU/ARM-compatible) not buffalo_l (GPU only)
# buffalo_l is the default on Windows; must set INSIGHTFACE_MODEL=buffalo_sc on Jetson
```

### Anti-Patterns to Avoid

- **Re-implementing features in validation scripts:** Smoke tests call the live API — they never duplicate extraction or search logic.
- **Skipping Jetson OOM validation:** The backend is limited to 2 GB RAM in compose.jetson.yml. A combined Surya + CLIP + insightface load has not been measured on Xavier. Validate that `RECOGNITION_BATCH_SIZE=100` and `ViT-B/32` constraints prevent OOM.
- **Marking video-frame face detection as "complete" without a decision:** `TODO(EXTR-08)` is documented in `service.py`. This phase must either implement the gap or explicitly defer it to v3 with an entry in REQUIREMENTS.md.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Container health monitoring | Custom polling loop | `docker compose ps --format json` + existing healthchecks | Already wired in compose.yml |
| API smoke assertions | Full integration test harness | Extend `scripts/smoke-test.sh` with new API calls | Simpler, already deployed on target |
| ARM64 wheel detection | Custom platform check in Python | Dockerfile ARG + `uname -m` guard | Docker BuildKit supports `--platform` natively |
| Requirement traceability | New tracking system | REQUIREMENTS.md traceability table (already exists) | Just update Status column |

**Key insight:** This phase is glue and verification, not construction. Heavy tooling investment is the wrong call.

---

## Common Pitfalls

### Pitfall 1: Assuming Unit Tests Prove End-to-End Correctness

**What goes wrong:** Every unit test passes (mocked Qdrant, mocked fastembed, mocked insightface) yet a real index run fails because Qdrant collection names changed or the CLIP model download requires network access inside Docker.
**Why it happens:** Unit tests mock infrastructure; integration gaps are invisible until real services run.
**How to avoid:** Plan 18-02 requires an actual index run against a real local folder on the Windows machine with Docker Compose running all four services.
**Warning signs:** Unit suite green but `GET /api/index/status` returns no sources or errors array non-empty.

### Pitfall 2: Jetson OOM from Concurrent Model Loads

**What goes wrong:** Backend starts, hardware profile detects `cpu_only` tier (no pynvml support on Jetson in Docker), selects `all-MiniLM-L6-v2` embedding model but still loads CLIP (340 MB) + CrossEncoder (85 MB) + insightface (buffalo_sc ~350 MB) into a 2 GB container RAM limit.
**Why it happens:** Model loading is eager — CLIPPipeline and FacePipeline instantiate models in `__init__`, which is called from `_make_indexer_service()` on every index trigger.
**How to avoid:** Measure peak RSS during a Jetson index run. If it approaches 2 GB limit, either (a) raise the backend memory limit in compose.jetson.yml or (b) add lazy model loading behind a flag.
**Warning signs:** Container exits with code 137 (OOM-kill) during index run.

### Pitfall 3: onnxruntime-gpu Not Available on ARM64

**What goes wrong:** `fastembed` or `insightface` attempts to import `onnxruntime-gpu` which has no Jetson ARM64 wheel on PyPI. Container build fails with "no matching distribution found."
**Why it happens:** NVIDIA only provides `onnxruntime-gpu` for x86-64; ARM64 Jetson users must use CPU onnxruntime (GPU acceleration goes through TensorRT, not ONNX Runtime GPU package).
**How to avoid:** The backend Dockerfile needs a conditional: if building for `linux/arm64`, install `onnxruntime` (CPU) instead of the GPU variant. `fastembed` CPU path is sufficient for Jetson given the `cpu_only` hardware tier.
**Warning signs:** `pip install fastembed` or `qdrant-client[fastembed]` fails during Docker build on Jetson.

### Pitfall 4: surya-ocr PyTorch ARM64 Dependency

**What goes wrong:** `surya-ocr` has a transitive dep on `torch`. PyPI `torch` wheels for ARM64 are not JetPack-compatible. Installing from PyPI gives a CPU-only or non-functional torch.
**Why it happens:** NVIDIA distributes JetPack-compatible PyTorch from their own index, not PyPI.
**How to avoid:** Jetson Dockerfile must install torch from the NVIDIA L4T wheel index before installing surya-ocr:
```dockerfile
ARG JETPACK_MAJOR_MINOR=60
RUN pip install torch --index-url \
    https://developer.download.nvidia.com/compute/redist/jp/v${JETPACK_MAJOR_MINOR}/pytorch/
```
**Warning signs:** `import torch; print(torch.cuda.is_available())` returns False on Jetson, or surya falls back to Tesseract permanently.

### Pitfall 5: insightface buffalo_l vs buffalo_sc on Jetson

**What goes wrong:** InsightFace defaults to downloading `buffalo_l` model (~326 MB, CUDA-dependent). On Jetson ARM64 without proper CUDA support in the container, loading fails or is very slow.
**Why it happens:** `buffalo_l` includes RetinaFace (GPU) detection; `buffalo_sc` uses lighter scrfd-based detection that runs on CPU.
**How to avoid:** Set `INSIGHTFACE_MODEL=buffalo_sc` environment variable in compose.jetson.yml. The FacePipeline must respect this env var (verify current implementation or add support).
**Warning signs:** FacePipeline `__init__` hangs or raises CUDA errors on Jetson.

### Pitfall 6: stub-data.ts Not Imported But Still Present

**What goes wrong:** UI-01 acceptance criterion ("all stub/mock data removed") is technically satisfied at the component level but `stub-data.ts` still exists in `src/lib/`. Future developers may accidentally use it.
**Why it happens:** The file was never deleted after Phase 13 removed all imports.
**How to avoid:** Delete `frontend/src/lib/stub-data.ts` in Plan 18-01. Run `vitest` to confirm no test imports it.

### Pitfall 7: DB and Qdrant State from Development Pollutes Smoke Test

**What goes wrong:** Smoke test runs against a dev database that has stub/partial data, causing false positives (results return but from old development state, not the fresh index run).
**Why it happens:** `data/personalsearch.db` and `qdrant_data` Docker volume persist across runs.
**How to avoid:** Smoke test procedure must explicitly reset state: stop containers, remove volumes (`docker compose down -v`), restart, run bootstrap admin, register source, trigger index, then assert search results.

---

## Code Examples

### Verified Pattern: Running the Full Pytest Suite

```bash
# From repo root (backend)
cd D:/Git/PersonalSearch
uv run --package personalsearch-backend pytest backend/tests/ -x -q
```

### Verified Pattern: Running Vitest

```bash
cd D:/Git/PersonalSearch/frontend
npx vitest run
```

### Verified Pattern: Triggering Index Run via API

```bash
# POST /api/index/run — requires auth cookie
curl -s -b /tmp/cookie-jar -X POST http://localhost:8000/api/index/run
# Returns: {"status": "accepted", "message": "Full index run queued"}
```

### Verified Pattern: Checking Index Status

```bash
curl -s -b /tmp/cookie-jar http://localhost:8000/api/index/status
# Returns: [{source_id, is_running, processed, skipped, errors, last_run}]
```

### Verified Pattern: Text Search

```bash
curl -s -b /tmp/cookie-jar \
  -H "Content-Type: application/json" \
  -X POST http://localhost:8000/api/search \
  -d '{"query": "budget report"}'
```

### Verified Pattern: Image Search

```bash
curl -s -b /tmp/cookie-jar \
  -H "Content-Type: application/json" \
  -X POST http://localhost:8000/api/image-search \
  -d '{"query": "sunset over mountains"}'
```

### Verified Pattern: Jetson ARM64 Dockerfile Build Guard

```dockerfile
# At top of backend/Dockerfile — add before pip installs
ARG TARGETPLATFORM
RUN if [ "$TARGETPLATFORM" = "linux/arm64" ]; then \
      pip install onnxruntime; \
    else \
      pip install onnxruntime-gpu; \
    fi
```

---

## Requirement Coverage Map

All 46 v2.0 requirements are implemented. The table below maps each to its Phase 18 verification method.

| Req ID | Primary Verification | Notes |
|--------|---------------------|-------|
| FOUND-01 | Alembic `upgrade head` succeeds | Run on fresh DB |
| FOUND-02 | Login with Argon2id credentials returns JWT cookie | Smoke test step 1 |
| FOUND-03 | POST /admin/users CRUD round-trip | Admin API smoke |
| FOUND-04 | POST /admin/groups CRUD round-trip | Admin API smoke |
| FOUND-05 | POST /admin/sources register + grant | Admin API smoke |
| EXTR-01 | Index a real PDF; search returns its content | Windows smoke run |
| EXTR-02 | Index a real DOCX; search returns its content | Windows smoke run |
| EXTR-03 | Index a .md or .py file; search returns its content | Windows smoke run |
| EXTR-04 | Index a scanned PDF or low-quality image; OCR text returned | Windows smoke run |
| EXTR-05 | Chunks table has >1 row for multi-page PDFs | DB query after index |
| EXTR-06 | Image search returns real image results | Windows smoke run |
| EXTR-07 | Index a short video; image_clips collection has >3 points for it | Qdrant point count check |
| EXTR-08 | Face detections exist in DB after indexing a photo set | DB query + known-gap decision for video frames |
| INDX-01 | Full 9-stage pipeline completes without error in logs | Log inspection |
| INDX-02 | No "text" key in Qdrant chunk payloads | Qdrant point inspection |
| INDX-03 | Manual index trigger via API succeeds | Smoke test |
| INDX-04 | APScheduler job registered at startup | Log line "Index scheduler started" |
| INDX-05 | Re-index unchanged file set shows skipped=N, processed=0 | Two consecutive runs |
| INDX-06 | GET /api/index/status returns per-source stats | Smoke test |
| QURY-01 | Text search returns ranked results from real index | Windows smoke run |
| QURY-02 | Query with no local match triggers DuckDuckGo fallback | Manual test or mocked threshold |
| QURY-03 | LLM context assembled with full-file content for small files | Log inspection |
| QURY-04 | SSE stream returns real Ollama tokens | EventSource trace in browser |
| QURY-05 | Image text search returns real image thumbnails | /images page smoke |
| QURY-06 | Image upload returns similar images | /images page smoke |
| QURY-07 | Name search returns images of named person | /faces page smoke |
| QURY-08 | Face upload search returns matching images | /faces page smoke |
| FACE-01 | POST /api/faces/cluster creates Person rows | Admin API call |
| FACE-02 | Face tagging page shows clusters and confirm/reject works | Manual UI smoke |
| FACE-03 | Name search works after tagging | Smoke test |
| FACE-04 | Re-index does not destroy name assignments | Two-run test |
| SRCS-01 | LocalSourceConnector indexes local path | Windows smoke run |
| SRCS-02 | SSHSourceConnector indexes remote path | Requires SSH target (may be manual) |
| SRCS-03 | Source hostname recorded on files | DB query |
| UI-01 | No component imports from stub-data.ts | File deleted; vitest confirms |
| UI-02 | Search results show real file_path, snippet, source | UI smoke |
| UI-03 | LLM answer panel streams real Ollama tokens | UI smoke |
| UI-04 | /directories page add/remove source round-trips | UI smoke |
| UI-05 | Index trigger from UI shows progress | UI smoke |
| UI-06 | /faces page CRUD and confirm/reject works | UI smoke |
| UI-07 | /admin page user/group/source management works | UI smoke |
| UI-08 | Open Folder button calls /api/open-folder | UI smoke (Windows only) |
| UI-09 | Filter panel shows real source paths | UI smoke |
| USER-01 | Restricted source invisible to non-granted user | Two-user test |
| USER-02 | Admin can set source public/private | Admin API smoke |
| USER-03 | Qdrant payload filtering enforces visibility | DB + Qdrant inspection |

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| insightface buffalo_l (GPU, 326 MB) | buffalo_sc must be used on Jetson ARM64 | Phase 15 | Jetson Dockerfile needs env var |
| `onnxruntime-gpu` (x86 only) | `onnxruntime` (CPU) on ARM64 | Phase 14 | Dockerfile conditional needed |
| PyPI torch for surya | NVIDIA L4T index torch for Jetson | Phase 9 | Jetson Dockerfile must add pre-install step |
| RECOGNITION_BATCH_SIZE=256 (surya default) | RECOGNITION_BATCH_SIZE=100 | Phase 11 decision | Must be in compose.4070ti.yml env |
| Plain smoke-test.sh (infrastructure only) | e2e-smoke.sh (acceptance criteria) | Phase 18 | New script to write |

**Documented deferral from prior phases:**
- `TODO(EXTR-08)` in `service.py:185`: Video keyframe face detection. VideoKeyframeExtractor deletes temp files after CLIP upsert, leaving no saved paths for FacePipeline. Phase 18 must decide: implement the path-save fix (moderate effort) or defer to v3 with REQUIREMENTS.md entry. Both are valid; the decision must be made explicit.

---

## Known Gaps and Known-Good Decisions

### Known Gaps to Resolve in Phase 18

1. **Video-frame face detection (EXTR-08 partial):** The `TODO(EXTR-08)` comment documents that video keyframes are processed by CLIP but not by FacePipeline. The fix is to save keyframe temp files to a persistent directory and pass those paths to `face_pipeline.process_image()` in a loop after the CLIP upsert. Alternatively, defer to v3 and update REQUIREMENTS.md. The planner should pick one.

2. **`stub-data.ts` deletion:** `frontend/src/lib/stub-data.ts` still exists. It is not imported by any component or test file. Delete it.

3. **Jetson Dockerfile platform conditioning:** `backend/Dockerfile` has no ARM64 vs x86 conditional for onnxruntime or torch. This must be added for Jetson to work.

4. **compose.jetson.yml missing env vars:** `RECOGNITION_BATCH_SIZE=100` and `INSIGHTFACE_MODEL=buffalo_sc` are documented decisions but are not present in `compose.jetson.yml`. Add them.

5. **compose.4070ti.yml missing env vars:** `RECOGNITION_BATCH_SIZE=100` is documented as the correct batch size to avoid OOM on 4070 Ti (12 GB VRAM) with embedding model resident. Verify it is set.

6. **No e2e acceptance smoke script:** `scripts/smoke-test.sh` tests container health only. A second script `scripts/e2e-smoke.sh` is needed for API-level acceptance criteria.

### Known-Good from Prior Phases (do NOT change)

- `CLIP_DIM = 512` (ViT-B/32 only) — do not change to ViT-L/14
- `apscheduler<4.0` — v4.x is pre-release with breaking API
- `insightface==0.2.1` — only version with Windows binary wheel
- `pillow>=10.2.0,<11.0.0` — surya-ocr constraint
- `StaticPool` for SQLite in-memory test fixtures
- Auth uses cookie (not Authorization header) — SSE requires cookies not to be blocked by browser

---

## Open Questions

1. **Video-frame face detection (EXTR-08)**
   - What we know: VideoKeyframeExtractor saves frames to temp files that are deleted after CLIP upsert. FacePipeline needs persistent file paths.
   - What's unclear: Is this worth implementing in Phase 18 or should it go to v3?
   - Recommendation: Implement in Plan 18-01 if it can be done in <2 hours (change VideoKeyframeExtractor to return saved paths, then unlink after face processing). Otherwise defer to v3 explicitly.

2. **Jetson JetPack version to target**
   - What we know: compose.jetson.yml says "JetPack 5.x and 6.x" for dustynv/ollama. The NVIDIA L4T PyTorch URL includes the JetPack version (e.g., `jp/v60/`).
   - What's unclear: The actual JetPack version installed on the target Xavier.
   - Recommendation: Parameterize with a Dockerfile ARG `JETPACK_MAJOR_MINOR` defaulting to `60` (JetPack 6.0). Document how to override.

3. **SRCS-02 Smoke Test (SSH)**
   - What we know: SSH source connector requires a remote host with SSH access and test data.
   - What's unclear: Is the SSH target available during Phase 18 smoke runs?
   - Recommendation: Mark SRCS-02 as "manual verification with real SSH target" in the acceptance matrix. Do not block phase completion on it.

4. **Relevance gate threshold (0.3)**
   - What we know: STATE.md records this as "empirical starting point — needs tuning after Phase 13 with real indexed data."
   - What's unclear: Has tuning happened? Does the threshold cause false-negatives on real queries?
   - Recommendation: Include a smoke test step that queries with a known-good term and verifies the fallback is NOT triggered (i.e., local results ARE considered relevant).

---

## Validation Architecture

> nyquist_validation is enabled in .planning/config.json.

### Test Framework

| Property | Value |
|----------|-------|
| Backend framework | pytest 9.x |
| Backend config | `backend/pyproject.toml` → `[tool.pytest.ini_options] testpaths = ["tests"]` |
| Backend quick run | `uv run --package personalsearch-backend pytest backend/tests/ -x -q` |
| Backend full suite | `uv run --package personalsearch-backend pytest backend/tests/ -v` |
| Frontend framework | Vitest 4.x |
| Frontend config | `frontend/vite.config.ts` → `test.include: ['src/**/*.{test,spec}.{js,ts}']` |
| Frontend quick run | `cd frontend && npx vitest run` |
| Frontend full suite | `cd frontend && npx vitest run --reporter=verbose` |

### Phase Requirements to Test Map

Phase 18 has no new requirements. The test map covers the integration validation deliverables:

| Deliverable | Behavior | Test Type | Automated Command | Notes |
|-------------|----------|-----------|-------------------|-------|
| stub-data.ts deleted | No file at `frontend/src/lib/stub-data.ts` | file-system | `test -f frontend/src/lib/stub-data.ts && exit 1 || exit 0` | Simple existence check |
| Frontend suite green | All vitest tests pass | unit | `cd frontend && npx vitest run` | Confirms deletion didn't break imports |
| Backend suite green | All pytest tests pass | unit | `uv run --package personalsearch-backend pytest backend/tests/ -x -q` | Full regression gate |
| Compose files correct | Required env vars present in compose files | manual / grep | `grep RECOGNITION_BATCH_SIZE compose.4070ti.yml compose.jetson.yml` | Manual review |
| e2e-smoke.sh exists | Script file present and executable | file-system | `bash scripts/e2e-smoke.sh` | Requires running stack |
| Jetson Dockerfile builds | ARM64 Docker build succeeds | build | `docker buildx build --platform linux/arm64 -f backend/Dockerfile .` | On x86 with QEMU or on Xavier |

### Sampling Rate

- **Per task commit:** `uv run --package personalsearch-backend pytest backend/tests/ -x -q && cd frontend && npx vitest run`
- **Per wave merge:** Full suite (same commands, `-v` for verbose)
- **Phase gate:** Full suite green + manual smoke on Windows RTX 4070 Ti before `/gsd:verify-work`

### Wave 0 Gaps

None — no new test files are needed in Wave 0. This phase inherits the existing fully-green test infrastructure from Phases 10–17. The new deliverables are scripts (smoke test) and fixes (Dockerfile, compose YAML, stub file deletion), which are validated by the existing suites plus manual smoke runs.

---

## Sources

### Primary (HIGH confidence — direct codebase inspection)

- `D:/Git/PersonalSearch/backend/app/indexer/service.py` — 9-stage pipeline, TODO(EXTR-08) gap
- `D:/Git/PersonalSearch/backend/app/indexer/clip_pipeline.py` — CLIP ViT-B/32, 512-dim
- `D:/Git/PersonalSearch/backend/app/main.py` — lifespan wiring, all router mounts
- `D:/Git/PersonalSearch/backend/app/hardware.py` — HARDWARE_PROFILE env override, tier thresholds
- `D:/Git/PersonalSearch/backend/app/db/models.py` — full ORM schema
- `D:/Git/PersonalSearch/backend/pyproject.toml` — all pinned dependencies
- `D:/Git/PersonalSearch/compose.jetson.yml` — Jetson memory limits, runtime nvidia
- `D:/Git/PersonalSearch/compose.4070ti.yml` — 4070 Ti GPU passthrough, memory limits
- `D:/Git/PersonalSearch/compose.yml` — base service config
- `D:/Git/PersonalSearch/backend/Dockerfile` — current build (no ARM64 conditioning)
- `D:/Git/PersonalSearch/scripts/smoke-test.sh` — existing Phase 2 smoke test scope
- `D:/Git/PersonalSearch/frontend/src/lib/stub-data.ts` — confirmed not imported in routes
- `D:/Git/PersonalSearch/.planning/STATE.md` — blockers section (Jetson wheel issues)
- `D:/Git/PersonalSearch/.planning/REQUIREMENTS.md` — 46 requirements, traceability table
- `D:/Git/PersonalSearch/.planning/ROADMAP.md` — Phase 18 success criteria

### Secondary (MEDIUM confidence — STATE.md decisions accumulated across phases)

- Surya `RECOGNITION_BATCH_SIZE=100` — Phase 11 decision, documented in STATE.md
- `insightface==0.2.1` Windows-only wheel constraint — Phase 15 decision, STATE.md
- `onnxruntime-gpu` has no ARM64 PyPI wheel — Phase 9/15 blocker, STATE.md

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — no new deps; all tooling directly inspected
- Architecture: HIGH — based on direct codebase inspection
- Pitfalls: HIGH — derived from STATE.md decisions and documented blockers
- Jetson ARM64 specifics: MEDIUM — based on NVIDIA documentation patterns and STATE.md blockers; actual JetPack version of target device is unknown

**Research date:** 2026-03-18
**Valid until:** 2026-04-18 (stable — no fast-moving ecosystem changes expected)
