---
gsd_state_version: 1.0
milestone: v2.0
milestone_name: Full Search
status: planning
stopped_at: Completed 18-03-PLAN.md — Phase 18 Integration Hardening complete (Jetson validation deferred)
last_updated: "2026-03-20T22:46:59.304Z"
last_activity: 2026-03-11 — v2.0 roadmap created; 9 phases (10–18), 46 requirements mapped
progress:
  total_phases: 9
  completed_phases: 9
  total_plans: 44
  completed_plans: 44
  percent: 0
---

# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-03-11 after v2.0 milestone start)

**Core value:** Find any file or piece of information across all your drives instantly through natural language, with full source traceability and visual context — without relying on cloud services.
**Current focus:** Phase 10 — Schema & Auth Foundation (ready to plan)

## Current Position

Phase: 10 of 18 (Schema & Auth Foundation)
Plan: — (not yet planned)
Status: Ready to plan
Last activity: 2026-03-11 — v2.0 roadmap created; 9 phases (10–18), 46 requirements mapped

Progress: [░░░░░░░░░░] 0%

## Performance Metrics

**Velocity:**
- Total plans completed: 0 (v2.0)
- Average duration: — (no v2.0 plans yet)
- Total execution time: 0 hours

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| - | - | - | - |

*Updated after each plan completion*
| Phase 10-schema-auth-foundation P01 | 15 | 2 tasks | 6 files |
| Phase 10-schema-auth-foundation P02 | 6 | 2 tasks | 6 files |
| Phase 10-schema-auth-foundation P03 | 3 | 1 tasks | 3 files |
| Phase 10-schema-auth-foundation P04 | 5 | 1 tasks | 2 files |
| Phase 11-content-extraction-engine P04 | 25 | 1 tasks | 12 files |
| Phase 11-content-extraction-engine P02 | 7 | 1 tasks | 4 files |
| Phase 11-content-extraction-engine P01 | 7 | 2 tasks | 12 files |
| Phase 11 P03 | 15 | 1 tasks | 2 files |
| Phase 12-text-indexing-pipeline P01 | 10 | 2 tasks | 8 files |
| Phase 12-text-indexing-pipeline P02 | 2 | 2 tasks | 5 files |
| Phase 12-text-indexing-pipeline P03 | 2 | 2 tasks | 6 files |
| Phase 12-text-indexing-pipeline P04 | 4 | 2 tasks | 3 files |
| Phase 13-text-search-query-pipeline-frontend-wiring P01 | 8 | 2 tasks | 6 files |
| Phase 13-text-search-query-pipeline-frontend-wiring P04 | 2 | 2 tasks | 2 files |
| Phase 13-text-search-query-pipeline-frontend-wiring P02 | 4 | 2 tasks | 5 files |
| Phase 13-text-search-query-pipeline-frontend-wiring P03 | 5 | 2 tasks | 3 files |
| Phase 13-text-search-query-pipeline-frontend-wiring P06 | 20 | 2 tasks | 4 files |
| Phase 13-text-search-query-pipeline-frontend-wiring P05 | 196 | 2 tasks | 5 files |
| Phase 13-text-search-query-pipeline-frontend-wiring P07 | 21 | 3 tasks | 5 files |
| Phase 13 P08 | 15 | 2 tasks | 9 files |
| Phase 14-image-video-pipeline P02 | 25 | 2 tasks | 4 files |
| Phase 14-image-video-pipeline P03 | 15 | 2 tasks | 3 files |
| Phase 14-image-video-pipeline P01 | 15 | 3 tasks | 3 files |
| Phase 14-image-video-pipeline P04 | 15 | 1 tasks | 2 files |
| Phase 14-image-video-pipeline P05 | 10 | 2 tasks | 5 files |
| Phase 15-face-pipeline P01 | 4 | 2 tasks | 6 files |
| Phase 15-face-pipeline P02 | 9 | 2 tasks | 3 files |
| Phase 15-face-pipeline P03 | 6 | 2 tasks | 2 files |
| Phase 15-face-pipeline P04 | 8 | 2 tasks | 2 files |
| Phase 15-face-pipeline P05 | 10 | 2 tasks | 5 files |
| Phase 15-face-pipeline P06 | 20 | 2 tasks | 4 files |
| Phase 15-face-pipeline P06 | 20 | 2 tasks | 4 files |
| Phase 16-ssh-source-connector P01 | 4 | 2 tasks | 8 files |
| Phase 16-ssh-source-connector P02 | 8 | 2 tasks | 2 files |
| Phase 16-ssh-source-connector P03 | 7 | 2 tasks | 4 files |
| Phase 17-multi-user-groups-admin-ui P02 | 3 | 2 tasks | 7 files |
| Phase 17-multi-user-groups-admin-ui P01 | 4 | 2 tasks | 2 files |
| Phase 17-multi-user-groups-admin-ui P03 | 8 | 2 tasks | 2 files |
| Phase 17-multi-user-groups-admin-ui P03 | 20 | 3 tasks | 2 files |
| Phase 18-integration-hardening P01 | 4 | 2 tasks | 8 files |
| Phase 18-integration-hardening P02 | 2d | 2 tasks | 1 files |
| Phase 18-integration-hardening P03 | 290 | 1 tasks | 1 files |
| Phase 18-integration-hardening P03 | 10 | 2 tasks | 1 files |

## Accumulated Context

### Decisions

All decisions logged in PROJECT.md Key Decisions table.

Key architectural carry-forwards for v2.0:
- Provider abstractions in place — embedding/vector backends wire without changing callers
- Auth must upgrade from plaintext env var to Argon2id DB-backed (FOUND-02) before any multi-user work
- PermissionFilteredQuery base class must be built in Phase 10 — never rely on per-endpoint callouts
- BM25: set `SparseVectorParams(modifier=Modifier.IDF)` at collection creation or keyword search silently degrades
- Surya batch size: set `RECOGNITION_BATCH_SIZE=100` (not default 256) — 4070 Ti OOMs with embedding model resident
- CLIP model: ViT-B/32 only (0.9 GB fp16) — ViT-L/14 exhausts 12 GB VRAM combined with other models
- PyMuPDF: always use `with fitz.open(path) as doc:` — unclosed docs cause monotonic memory growth
- [Phase 10-schema-auth-foundation]: All new ORM models in single models.py — required for Base.metadata.create_all in test fixtures
- [Phase 10-schema-auth-foundation]: SQLite batch_alter_table used for files.source_id — SQLite does not support native ALTER TABLE ADD COLUMN with FK
- [Phase 10-schema-auth-foundation]: Wave 0 test stubs use pytest.mark.skip so subsequent plans have runnable test targets without pre-existing failures
- [Phase 10-schema-auth-foundation]: SQLite in-memory test DB requires StaticPool — without it each new async connection gets a fresh empty DB
- [Phase 10-schema-auth-foundation]: Bootstrap admin CLI uses sys.exit(1) guard on non-empty users table to prevent accidental overwrites
- [Phase 10-schema-auth-foundation]: StaticPool required in TestClient fixtures for in-memory SQLite admin tests
- [Phase 10-schema-auth-foundation]: _admin naming convention for auth-only Depends parameters in admin router
- [Phase 10-schema-auth-foundation]: Admin bypass: is_admin=True users see all source IDs without grants — simplifies admin tooling
- [Phase 10-schema-auth-foundation]: Set-based accumulation for PermissionFilteredQuery deduplication — avoids SQL DISTINCT and handles all overlap cases cleanly
- [Phase 10-schema-auth-foundation]: make_pfq helper uses object.__new__() to unit-test FastAPI Depends() classes without HTTP layer
- [Phase 11-content-extraction-engine]: chardet confidence threshold set to 0.7 for plaintext encoding detection; below threshold uses utf-8 errors=replace
- [Phase 11-content-extraction-engine]: PlaintextExtractor returns single ExtractedChunk for full file content; chunking done later by ChunkingService
- [Phase 11-content-extraction-engine]: insert_textbox() required for dense PDF test fixtures -- insert_text() clips at page width
- [Phase 11-content-extraction-engine]: OfficeExtractor: openpyxl data_only=True prevents formula strings; PPTX shape_type==13 for pictures; DOCX single chunk assembly
- [Phase 11-content-extraction-engine]: surya-ocr requires pillow<11.0.0 — constrained to pillow>=10.2.0,<11.0.0 in pyproject.toml
- [Phase 11-content-extraction-engine]: Wave 0 stubs use pytest.mark.skip so subsequent plans have runnable targets without pre-existing failures
- [Phase 11-content-extraction-engine]: ExtractionResult unified return type for all extractor classes — Phase 12 indexer depends on this contract
- [Phase 11-content-extraction-engine]: ExtractorDispatcher unsupported extensions return ExtractionResult(error=...) — never raise; callers need no knowledge of file types
- [Phase 11-content-extraction-engine]: ChunkingService routes by extension; code extensions use from_language(); prose uses 512-token recursive split with 50-token overlap
- [Phase 12-text-indexing-pipeline]: apscheduler pinned <4.0 — 4.x is pre-release with breaking API changes
- [Phase 12-text-indexing-pipeline]: Wave 0 stubs use pytest.mark.skip (not xfail) — skipped tests exit 0 for CI without running code
- [Phase 12-text-indexing-pipeline]: uuid5(NAMESPACE_URL, file_id:chunk_index) for deterministic Qdrant point IDs — same file+chunk always maps to same UUID
- [Phase 12-text-indexing-pipeline]: QdrantVectorDBProvider.upsert() fixed to use provided ids parameter — uuid4 bug prevented idempotent indexing
- [Phase 12-text-indexing-pipeline]: EmbedPipeline payload must never contain raw text key (INDX-02) — enforced with runtime assertion
- [Phase 12-text-indexing-pipeline]: _process_file() returns bool (skipped) not self._was_skipped instance variable — avoids mutable state on self
- [Phase 12-text-indexing-pipeline]: APScheduler shutdown() raises SchedulerNotRunningError before start() — test_scheduler_job_registered skips shutdown
- [Phase 12-text-indexing-pipeline]: MockEmbedPipeline in service tests bypasses EmbedPipeline entirely — no live Qdrant needed for service unit tests
- [Phase 12-text-indexing-pipeline]: Use plain _FakeUser class (not User.__new__) in test dependency override — SQLAlchemy ORM requires _sa_instance_state
- [Phase 12-text-indexing-pipeline]: Guard _scheduler.shutdown() with try/except in lifespan — APScheduler raises SchedulerNotRunningError if multiple TestClient contexts share the same app instance
- [Phase 13-text-search-query-pipeline-frontend-wiring]: pytest.mark.skip used for Wave 0 stubs — skipped tests exit 0 for CI, consistent with Phase 10-12 convention
- [Phase 13-text-search-query-pipeline-frontend-wiring]: mock_ollama_client uses async generator _fake_generate to match Ollama streaming API contract
- [Phase 13-text-search-query-pipeline-frontend-wiring]: Vitest describe.skip for frontend Wave 0 stubs — entire block skipped so suite exits 0 without test infrastructure dependencies
- [Phase 13-text-search-query-pipeline-frontend-wiring]: types.ts uses backend field names (snake_case) directly — no mapping layer between fetch response and component props
- [Phase 13-text-search-query-pipeline-frontend-wiring]: streamAnswer returns raw EventSource instance — caller manages lifecycle for flexibility
- [Phase 13-text-search-query-pipeline-frontend-wiring]: All async API helpers throw Error on non-ok HTTP — components handle errors at call site
- [Phase 13-text-search-query-pipeline-frontend-wiring]: CrossEncoder _RERANKER singleton at module level — tests patch app.query.service._RERANKER to avoid 85MB model load in unit tests
- [Phase 13-text-search-query-pipeline-frontend-wiring]: assemble_context uses (full_text, chunk_meta) signature — caller provides pre-read text; no file I/O in context module
- [Phase 13-text-search-query-pipeline-frontend-wiring]: FastAPI 0.135 SSE: endpoint must be async generator (yield ServerSentEvent) — returning EventSourceResponse(generator()) fails
- [Phase 13-text-search-query-pipeline-frontend-wiring]: ollama.AsyncClient.generate(stream=True) returns async generator directly — do NOT await it
- [Phase 13-text-search-query-pipeline-frontend-wiring]: FilterPanel filters by file_path prefix for source matching — avoids needing source_id in SearchResult
- [Phase 13-text-search-query-pipeline-frontend-wiring]: ResultCard file path displayed as span not file:// href — browsers block file:// navigation
- [Phase 13-text-search-query-pipeline-frontend-wiring]: AnswerPanel accepts query/perspective props; empty query = no stream opened
- [Phase 13-text-search-query-pipeline-frontend-wiring]: FilterPanel receives allResults (pre-filter) not displayedResults — preserves full facet set after filter
- [Phase 13-text-search-query-pipeline-frontend-wiring]: Nav bar replaces fixed logout div — logout merged into nav bar under data.user guard to avoid duplicate nav
- [Phase 13-text-search-query-pipeline-frontend-wiring]: client_with_db fixture seeds in-memory SQLite via sessionmaker context manager and overrides get_session — avoids shared state between test and seed transactions
- [Phase 13-text-search-query-pipeline-frontend-wiring]: ResultsList rerender() test verifies Svelte each-block key reconciliation — proves file_path key removes stale nodes on update
- [Phase 14-image-video-pipeline]: VideoKeyframeExtractor: use (total_frames-1)/fps as last_ts to avoid seeking past end of video
- [Phase 14-image-video-pipeline]: CLIPPipeline: mock ImageEmbedding at module level in tests to prevent 340 MB ONNX download
- [Phase 14-image-video-pipeline]: GIF treated as single-frame still image (not video); animated GIF keyframing out of scope per REQUIREMENTS.md
- [Phase 14-image-video-pipeline]: ImageExtractor and VideoStubExtractor return empty chunks; CLIP embedding and keyframe extraction done downstream by CLIPPipeline
- [Phase 14-image-video-pipeline]: Wave 0 stubs for image/video pipeline use pytest.mark.skip (not xfail) — consistent with Phases 10-13 convention
- [Phase 14-image-video-pipeline]: clip_pipeline=None default in IndexerService preserves backward compat — existing callers need no changes until router wires CLIPPipeline in
- [Phase 14-image-video-pipeline]: CLIP block placed after file_record flush so file_record.id is available for Qdrant point ID generation
- [Phase 14-image-video-pipeline]: extracted_images loop runs inside clip guard but outside image/video branch — PDFs with embedded images get CLIP embeddings even though MIME is application/pdf
- [Phase 14-image-video-pipeline]: ImageQueryService uses TextEmbedding('Qdrant/clip-ViT-B-32-text') for text-to-image — NOT the 768-dim nomic-embed used by QueryService (512-dim CLIP vectors)
- [Phase 14-image-video-pipeline]: image_router temp file upload uses NamedTemporaryFile(delete=False) + os.unlink in finally — fastembed ImageEmbedding requires file paths not bytes
- [Phase 15-face-pipeline]: Wave 0 stubs use pytest.mark.skip (not xfail) — consistent with Phases 10-14 convention; skipped tests exit 0 for CI
- [Phase 15-face-pipeline]: FaceDetection.file is one-way relationship — no face_detections backref on File to avoid circular complexity
- [Phase 15-face-pipeline]: insightface pinned to ==0.2.1 — only version with binary wheel on Windows; 0.7.3+ requires MSVC C++ Build Tools
- [Phase 15-face-pipeline]: insightface imported inside FacePipeline.__init__ so tests can mock insightface.app.FaceAnalysis before instantiation
- [Phase 15-face-pipeline]: uuid5(NAMESPACE_URL, '{file_id}:face:{i}') for deterministic Qdrant face point IDs — idempotent upsert across re-index runs
- [Phase 15-face-pipeline]: HDBSCAN with min_cluster_size=3 requires relative density contrast between clusters — single isolated group returns all noise; tests must use 2+ groups
- [Phase 15-face-pipeline]: face_pipeline=None default in IndexerService constructor — backward compat, mirrors clip_pipeline pattern from Phase 14
- [Phase 15-face-pipeline]: TODO(EXTR-08) comment documents video keyframe face detection deferral — VideoKeyframeExtractor deletes temp files after CLIP upsert so no paths available
- [Phase 15-face-pipeline]: CLIPPipeline and FacePipeline both wired in _make_indexer_service() — production indexer now runs CLIP + face embedding for every indexed image
- [Phase 15-face-pipeline]: ClusteringService imported at module level in face_router — required for unittest.mock.patch at module attribute level
- [Phase 15-face-pipeline]: _get_face_pipeline() defined in face_router as lazy singleton — avoids FacePipeline session constructor dependency for upload search
- [Phase 16-ssh-source-connector]: SSHClient.connect() always passes look_for_keys=False, allow_agent=False — prevents key agent discovery
- [Phase 16-ssh-source-connector]: load_ssh_creds() env vars take priority over JSON file; KeyError if neither found
- [Phase 16-ssh-source-connector]: delete_file_vectors() no-ops on empty list to avoid unnecessary Qdrant round-trips
- [Phase 16-ssh-source-connector]: Deletion detection runs before processing loop so stale rows are removed even when no new files arrive
- [Phase 16-ssh-source-connector]: stored_path = canonical_path or str(file_path) — backward compatible default for all existing _process_file callers
- [Phase 16-ssh-source-connector]: remote_mtime == 0.0 always triggers re-index — unknown mtime is safer to re-index than to skip
- [Phase 16-ssh-source-connector]: cleanup() guarded by hasattr — duck-typing keeps LocalSourceConnector unchanged
- [Phase 16-ssh-source-connector]: SSH credential endpoint uses monkeypatch on _CREDS_FILE for test isolation — avoids touching real data/ directory
- [Phase 16-ssh-source-connector]: SSH credential modal uses sshTarget=null as close mechanism — avoids separate boolean toggle
- [Phase 17-multi-user-groups-admin-ui]: GET /auth/me uses get_current_user Depends — raises 401 for unauthenticated; hooks.server.ts catch block sets locals.user=null on fetch failure for safe degradation; +layout.server.ts destructures username and is_admin explicitly to prevent authenticated boolean leaking to client
- [Phase 17-multi-user-groups-admin-ui]: PatchSourceRequest body model replaces is_public query param on patch_source — all PATCH endpoints in admin router now use Pydantic body
- [Phase 17-multi-user-groups-admin-ui]: delete_grant checks grant.source_id == source_id to prevent cross-source grant deletion
- [Phase 17-multi-user-groups-admin-ui]: Admin guard uses goto('/') inside onMount rather than +page.ts redirect — consistent with data.user from layout
- [Phase 17-multi-user-groups-admin-ui]: Grants panel lazy-loaded on source expand — avoids N API calls for all sources on mount
- [Phase 17-multi-user-groups-admin-ui]: Grant labels resolved from preloaded users/groups arrays — no extra fetch per grant
- [Phase 17-multi-user-groups-admin-ui]: Admin guard uses goto('/') inside onMount rather than +page.ts redirect — consistent with data.user from layout
- [Phase 17-multi-user-groups-admin-ui]: Grants panel lazy-loaded on source expand — avoids N API calls for all sources on mount
- [Phase 17-multi-user-groups-admin-ui]: Grant labels resolved from preloaded users/groups arrays — no extra fetch per grant
- [Phase 18-integration-hardening]: upsert_video_keyframes return type changed to tuple[list[str], list[str]] — caller (service.py) owns keyframe temp file cleanup after face processing
- [Phase 18-integration-hardening]: Dockerfile TARGETPLATFORM conditional uses /app/.venv/bin/pip after first uv sync — arm64 gets onnxruntime CPU; amd64 gets onnxruntime-gpu transitively
- [Phase 18-integration-hardening]: INSIGHTFACE_MODEL=buffalo_sc in compose.jetson.yml — lightweight CPU model required for Jetson (no ARM64 GPU wheel for onnxruntime)
- [Phase 18-integration-hardening]: Stage 5 keyframe cleanup loop placed outside face_pipeline guard — temp files always unlinked regardless of face_pipeline=None
- [Phase 18-integration-hardening]: SRCS-02 and QURY-02 marked manual-only in smoke script — cannot be automated without live SSH target or controlled relevance score observation
- [Phase 18-integration-hardening]: e2e-smoke.sh frontend health check uses -L follow-redirects — SvelteKit redirects unauthenticated / to /login
- [Phase 18-integration-hardening]: Consolidated ARM64 wheel block: JetPack torch + CPU onnxruntime installed together into .venv after first uv sync — replaces two-step approach from Plan 18-01
- [Phase 18-integration-hardening]: JETPACK_MAJOR_MINOR=60 default targets JetPack 6.0; boards on 5.x override via --build-arg JETPACK_MAJOR_MINOR=50
- [Phase 18-integration-hardening]: Jetson Xavier hardware validation deferred — hardware not available at time of execution; plan 18-03 done criteria explicitly allows jetson-skipped with documented rationale

### Pending Todos

None.

### Blockers/Concerns

- Jetson Xavier: Surya + CLIP require PyTorch from NVIDIA L4T index (not PyPI) — URL must match board JetPack version
- Jetson Xavier: `onnxruntime-gpu` has no ARM64 PyPI wheel — use CPU `onnxruntime` + `buffalo_sc` for InsightFace
- Relevance gate threshold (0.3) is an empirical starting point — needs tuning after Phase 13 with real indexed data

## Session Continuity

Last session: 2026-03-20T22:34:17.290Z
Stopped at: Completed 18-03-PLAN.md — Phase 18 Integration Hardening complete (Jetson validation deferred)
Resume file: None
