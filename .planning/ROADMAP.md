# Roadmap: PersonalSearch

## Milestones

- ✅ **v1.0 MVP** — Phases 1–9 (shipped 2026-03-10)
- 🚧 **v2.0 Full Search** — Phases 10–18 (in progress)

## Phases

<details>
<summary>✅ v1.0 MVP (Phases 1–9) — SHIPPED 2026-03-10</summary>

- [x] Phase 1: Project Scaffolding (2/2 plans) — completed 2026-03-07
- [x] Phase 2: Docker Foundation (2/2 plans) — completed 2026-03-07
- [x] Phase 3: Metadata Schema (2/2 plans) — completed 2026-03-08
- [x] Phase 4: Provider Abstractions (2/2 plans) — completed 2026-03-08
- [x] Phase 5: Hardware Profiles (2/2 plans) — completed 2026-03-08
- [x] Phase 6: File Crawling (3/3 plans) — completed 2026-03-09
- [x] Phase 7: Web UI Shell (3/3 plans) — completed 2026-03-09
- [x] Phase 8: Authentication (2/2 plans) — completed 2026-03-10
- [x] Phase 9: Deployment Configs (2/2 plans) — completed 2026-03-10

Full details: `.planning/milestones/v1.0-ROADMAP.md`

</details>

---

### 🚧 v2.0 Full Search (In Progress)

**Milestone Goal:** Deliver a fully functional, locally-running personal search system — real indexing pipeline, real search, real results, multi-user access control, and a UI to manage it all.

- [x] **Phase 10: Schema & Auth Foundation** - DB migration + Argon2id auth upgrade; every other phase depends on this (completed 2026-03-11)
- [x] **Phase 11: Content Extraction Engine** - Text, OCR, and file-type-aware chunking for all document types (completed 2026-03-12)
- [x] **Phase 12: Text Indexing Pipeline** - Full 9-stage indexer wired to Qdrant with dense + BM25 sparse vectors (completed 2026-03-12)
- [x] **Phase 13: Text Search, Query Pipeline & Frontend Wiring** - Hybrid search, real LLM answers, all stubs removed (completed 2026-03-12)
- [x] **Phase 14: Image & Video Pipeline** - CLIP embeddings, video keyframe extraction, image search (completed 2026-03-13)
- [x] **Phase 15: Face Pipeline** - Face detection, clustering, name tagging, face-based search (completed 2026-03-16)
- [x] **Phase 16: SSH Source Connector** - Pull remote files via SSH/SFTP into the local indexing pipeline (completed 2026-03-18)
- [x] **Phase 17: Multi-User Groups & Admin UI** - Source visibility enforcement and admin management page (completed 2026-03-18)
- [x] **Phase 18: Integration & Hardening** - End-to-end validation across all targets, edge case polish (completed 2026-03-20)

## Phase Details

### Phase 10: Schema & Auth Foundation
**Goal**: Users can log in with secure hashed credentials and admins can manage users, groups, and source paths via API — the schema and auth changes that every subsequent phase depends on are in place
**Depends on**: Phase 9 (v1.0 complete foundation)
**Requirements**: FOUND-01, FOUND-02, FOUND-03, FOUND-04, FOUND-05, USER-01
**Success Criteria** (what must be TRUE):
  1. A user can log in with a username and Argon2id-hashed password stored in the DB — the old single-user env var auth no longer functions
  2. An admin can create, edit, and deactivate user accounts via API and those changes take effect on the next login attempt
  3. An admin can create groups and assign users to groups via API
  4. An admin can register local source paths via API and assign them to specific users or groups
  5. Search results are scoped — a user only sees files from sources they have been explicitly granted access to
**Plans**: 4 plans

Plans:
- [ ] 10-01-PLAN.md — Alembic migration 0002, ORM models (User/Group/Source/SourceGrant), schema tests, Wave 0 test stubs
- [ ] 10-02-PLAN.md — DB-backed Argon2id login, upgraded get_current_user returning User ORM, require_admin, bootstrap CLI
- [ ] 10-03-PLAN.md — Admin CRUD router: user management, group management, source registration and grants
- [ ] 10-04-PLAN.md — PermissionFilteredQuery dependency (source-scoped access enforcement for USER-01)

### Phase 11: Content Extraction Engine
**Goal**: The system can extract clean, chunked text from every supported file type — PDFs (with quality-gated OCR fallback), Office documents, plain text, code, and markdown — ready to be embedded and indexed
**Depends on**: Phase 10
**Requirements**: EXTR-01, EXTR-02, EXTR-03, EXTR-04, EXTR-05
**Success Criteria** (what must be TRUE):
  1. Given a PDF, DOCX, XLSX, PPTX, TXT, or code file, the extractor returns clean text — no garbage characters, quality score >= 0.4
  2. A scanned PDF or low-quality text-layer PDF (quality score < 0.4) automatically triggers GPU-accelerated OCR (Surya primary, Tesseract CPU fallback) and returns legible text
  3. Images embedded inside documents are extracted as separate items and passed downstream for image processing
  4. Each file type is chunked using its appropriate strategy: code by function, PDF by page/section, XLSX by row group, PPTX one slide per chunk, prose by 512-token recursive split
**Plans**: 7 plans

Plans:
- [ ] 11-01-PLAN.md — Install extraction deps; base dataclasses (ExtractionResult, ExtractedChunk, ImageItem); Wave 0 test stubs (17 skipped tests across 7 files)
- [ ] 11-02-PLAN.md — PDFExtractor + pdf_text_quality heuristic; quality-gated OCR trigger (EXTR-01, EXTR-04) — TDD
- [ ] 11-03-PLAN.md — OfficeExtractor: DOCX paragraphs, XLSX row groups, PPTX slide-per-chunk (EXTR-02) — TDD
- [ ] 11-04-PLAN.md — PlaintextExtractor: TXT/MD/code with chardet encoding detection (EXTR-03) — TDD
- [ ] 11-05-PLAN.md — OCRService: Surya GPU primary with pytesseract CPU fallback; lazy import (EXTR-04) — TDD
- [ ] 11-06-PLAN.md — ChunkingService: prose 512-token recursive split + code from_language() (EXTR-05) — TDD
- [ ] 11-07-PLAN.md — ExtractorDispatcher wiring all extractors; full suite green, zero skips (EXTR-01–05)

### Phase 12: Text Indexing Pipeline
**Goal**: The indexer service runs the full pipeline end-to-end — discovering files from local sources, extracting and chunking text, generating dense + BM25 sparse embeddings, and upserting to Qdrant — on demand or on schedule
**Depends on**: Phase 11
**Requirements**: INDX-01, INDX-02, INDX-03, INDX-04, INDX-05, INDX-06, SRCS-01, SRCS-03
**Success Criteria** (what must be TRUE):
  1. A user can trigger a manual index run via API (per source or all sources) and the indexer processes all eligible files through all 9 pipeline stages
  2. The indexer runs automatically on a configurable schedule (APScheduler) without manual intervention
  3. Re-running the indexer on an unchanged file set produces no new DB writes — only files changed since last run (by hash + mtime) are reprocessed
  4. The indexer health/status endpoint shows per-source progress, last run time, file counts, and any errors from the most recent run
  5. Each indexed source records which machine it belongs to (hostname), enabling per-machine path tracking in the UI
**Plans**: 4 plans

Plans:
- [ ] 12-01-PLAN.md — Install apscheduler + fastembed deps; Wave 0 test scaffolding (10 skipped stubs across 6 files)
- [ ] 12-02-PLAN.md — LocalSourceConnector + EmbedPipeline (dense + BM25 upsert); fix QdrantVectorDBProvider uuid bug — TDD
- [ ] 12-03-PLAN.md — IndexerService (9-stage pipeline, incremental hash/mtime gate, chunk cleanup) + APScheduler scheduler — TDD
- [ ] 12-04-PLAN.md — FastAPI indexer router (POST /index/run, GET /index/status) + lifespan wiring; full suite green — TDD

### Phase 13: Text Search, Query Pipeline & Frontend Wiring
**Goal**: A user can type a natural language query and receive real hybrid search results with real LLM answers streamed from Ollama — all stub data removed, every UI component wired to live API responses
**Depends on**: Phase 12
**Requirements**: QURY-01, QURY-02, QURY-03, QURY-04, UI-01, UI-02, UI-03, UI-04, UI-05, UI-08, UI-09
**Success Criteria** (what must be TRUE):
  1. A text query returns real ranked results from the Qdrant index — correct file paths, snippets, and source metadata; no stub data anywhere in the UI
  2. The answer panel streams a real Ollama LLM response (dual-perspective) for each query, replacing the stub animation entirely
  3. The filter panel is populated from real indexed source paths and file types — selecting a filter narrows actual results from the index
  4. A user can add, remove, and trigger indexing of source paths from the directory manager page and see live per-source progress
  5. Clicking a result opens the file's folder in Windows Explorer via the local file opener
  6. When local retrieval score falls below threshold, the system falls back to web search rather than generating a low-quality LLM answer
**Plans**: 7 plans

Plans:
- [ ] 13-01-PLAN.md — Wave 0 test scaffolding (query package stubs + DirectoryManager stubs)
- [ ] 13-02-PLAN.md — QueryService: hybrid search, CrossEncoder reranking, relevance gate, context assembly (TDD)
- [ ] 13-03-PLAN.md — Query router: POST /search, GET /search/stream SSE, GET /search/facets, POST /open-folder (TDD)
- [ ] 13-04-PLAN.md — TypeScript types (SearchResult, FacetsResponse) + typed API helpers (api.ts)
- [ ] 13-05-PLAN.md — Frontend: +page.svelte, AnswerPanel, DualAnswerLayout wired to real API
- [ ] 13-06-PLAN.md — Frontend: FilterPanel (real facets) + ResultCard (Open Folder button)
- [ ] 13-07-PLAN.md — Frontend: Directory Manager page (/directories) with index trigger + live progress

### Phase 14: Image & Video Pipeline
**Goal**: The indexer generates CLIP semantic embeddings for all images and video keyframes, and users can search images by text description or find visually similar images
**Depends on**: Phase 12
**Requirements**: EXTR-06, EXTR-07, QURY-05, QURY-06
**Success Criteria** (what must be TRUE):
  1. After indexing a folder of photos, a user can search "sunset over mountains" and get back matching images based on visual content — no filename or tag metadata required
  2. Video files are indexed by extracting keyframes (minimum 3 frames; 1 frame per minute for clips up to 10 minutes) and each frame receives a CLIP embedding
  3. A user can select or upload an image and find visually similar images from the index
**Plans**: 6 plans

Plans:
- [ ] 14-01-PLAN.md — Wave 0 test scaffolding: 9 skipped stubs across 5 test files
- [ ] 14-02-PLAN.md — CLIPPipeline (upsert_image, upsert_extracted_image, upsert_video_keyframes) + VideoKeyframeExtractor — TDD (EXTR-06, EXTR-07)
- [ ] 14-03-PLAN.md — ImageExtractor + VideoStubExtractor + dispatcher extension + opencv-python dep (EXTR-06, EXTR-07)
- [ ] 14-04-PLAN.md — Wire CLIPPipeline into IndexerService Stage 4, replacing pass-through stub — TDD (EXTR-06, EXTR-07)
- [ ] 14-05-PLAN.md — ImageQueryService + image_router (POST /image-search, POST /image-search/similar, GET /image/serve) + main.py mount — TDD (QURY-05, QURY-06)
- [ ] 14-06-PLAN.md — Frontend /images page: text-to-image search + image upload + thumbnail grid + nav link (QURY-05, QURY-06)

### Phase 15: Face Pipeline
**Goal**: The system detects and clusters faces across all indexed images; users can assign names to face clusters, confirm/reject individual detections, and search for a person by name or by uploading a photo
**Depends on**: Phase 14
**Requirements**: EXTR-08, FACE-01, FACE-02, FACE-03, FACE-04, QURY-07, QURY-08, UI-06
**Notes**:
  - EXTR-08 partial coverage: Face detection runs for image/* MIME types. Video keyframe face detection is deferred because VideoKeyframeExtractor (Phase 14) deletes temp files after CLIP upsert, leaving no saved paths to process. A TODO comment in IndexerService documents this gap for a future phase.
**Success Criteria** (what must be TRUE):
  1. After indexing a photo collection, the system automatically clusters detected faces into groups representing distinct individuals — no manual input required to trigger clustering
  2. A user can open the face tagging page, review clusters, expand a cluster to see individual detections, confirm or reject each detection, and assign a name to the cluster
  3. A user can search by a person's assigned name (e.g. "Alice") and retrieve all images containing that person
  4. A user can upload a face photo and find all indexed images matching that person
  5. Name assignments survive re-index runs — a tagged person remains tagged after new photos are indexed without requiring re-confirmation
**Plans**: 6 plans

Plans:
- [ ] 15-01-PLAN.md — Alembic migration 0004 (persons + face_detections tables), ORM models, Wave 0 test stubs (EXTR-08, FACE-01, FACE-04)
- [ ] 15-02-PLAN.md — FacePipeline: InsightFace detection + ArcFace embedding + ANN person assignment — TDD (EXTR-08, FACE-04)
- [ ] 15-03-PLAN.md — ClusteringService: HDBSCAN bulk clustering with precomputed cosine distance — TDD (FACE-01, FACE-04)
- [ ] 15-04-PLAN.md — Wire FacePipeline into IndexerService Stage 5 (images only; video frame deferral documented via TODO) (EXTR-08)
- [ ] 15-05-PLAN.md — FaceQueryService + face_router: name search, upload search, cluster CRUD, detection listing + confirm/reject, POST /api/faces/cluster — TDD (FACE-02, FACE-03, QURY-07, QURY-08)
- [ ] 15-06-PLAN.md — Frontend /faces page: cluster grid, per-detection confirm/reject, name assignment, name search, upload search + nav link (UI-06, QURY-07, QURY-08)

### Phase 16: SSH Source Connector
**Goal**: The indexer can pull files from remote hosts over SSH/SFTP and process them through the same local indexing pipeline — remote files become searchable the same way local files are
**Depends on**: Phase 12
**Requirements**: SRCS-02
**Success Criteria** (what must be TRUE):
  1. A user can register an SSH source (host, path, credentials) via the directory manager and the indexer pulls and indexes files from that remote path on the next run
  2. Files pulled from an SSH source appear in search results with their remote path and hostname correctly attributed
  3. Renamed or deleted remote files are detected on the next index run and their chunks are removed from the index
**Plans**: 3 plans

Plans:
- [ ] 16-01-PLAN.md — Install paramiko; SSHSourceConnector + RemoteFileInfo + ssh_creds.py; EmbedPipeline.delete_file_vectors(); Wave 0 test stubs (SRCS-02)
- [ ] 16-02-PLAN.md — Wire SSH dispatch + deletion detection into IndexerService; canonical path storage; full suite green (SRCS-02)
- [ ] 16-03-PLAN.md — POST /admin/sources/{id}/ssh-credentials endpoint + frontend SSH type + credential modal (SRCS-02)

### Phase 17: Multi-User Groups & Admin UI
**Goal**: Source visibility is enforced at query time via Qdrant payload filtering and admins can manage users, groups, and source assignments from a dedicated admin UI page — no API calls or DB access required
**Depends on**: Phase 13, Phase 10
**Requirements**: USER-02, USER-03, UI-07
**Success Criteria** (what must be TRUE):
  1. An admin can mark a source as public (visible to all authenticated users) or restrict it to specific users or groups from the admin page — changes take effect on the next search
  2. Source visibility is enforced at query time via Qdrant payload filtering — a restricted source never appears in another user's results, including direct API calls
  3. The admin page provides full CRUD for users, groups, and source visibility assignments without requiring direct DB access
**Plans**: 3 plans

Plans:
- [ ] 17-01-PLAN.md — Backend grant endpoints (GET/DELETE /admin/sources/{id}/grants) + fix patch_source body
- [ ] 17-02-PLAN.md — GET /auth/me, admin TypeScript types + API helpers, is_admin layout wiring
- [ ] 17-03-PLAN.md — /admin SvelteKit page (Users/Groups/Sources tabs) + component tests

### Phase 18: Integration & Hardening
**Goal**: The complete v2.0 pipeline is validated end-to-end on all target hardware — no regressions, no orphaned stubs, no silent failures; v2.0 is ready to ship
**Depends on**: Phases 10–17 (all prior v2.0 phases complete)
**Requirements**: (cross-cutting validation — all 46 v2.0 requirements verified complete; no new requirements)
**Success Criteria** (what must be TRUE):
  1. A full index run on a real document collection (PDF, DOCX, images, video) followed by text, image, and face searches all return correct non-stub results on the Windows RTX 4070 Ti target
  2. The Jetson Xavier deployment starts, completes an index run, and returns search results without OOM-kill or missing wheel errors — CLIP and Surya ARM64 paths verified
  3. All 46 v2.0 requirements pass their acceptance criteria with no remaining stub data, mock responses, or hardcoded placeholders in any UI component or API endpoint
**Plans**: 3 plans

Plans:
- [ ] 18-01-PLAN.md — Stub cleanup, compose/Dockerfile config fixes, EXTR-08 video-keyframe face detection
- [ ] 18-02-PLAN.md — Write e2e-smoke.sh + Windows RTX 4070 Ti end-to-end smoke run (checkpoint)
- [ ] 18-03-PLAN.md — Jetson ARM64 Dockerfile hardening + Jetson deployment smoke run (checkpoint)

## Progress

**Execution Order:** 10 → 11 → 12 → 13 → 14 → 15 → 16 → 17 → 18
(Phases 14, 15, 16, 17 are additive after Phase 13 and can proceed in any order; Phase 15 must follow Phase 14)

| Phase | Milestone | Plans Complete | Status | Completed |
|-------|-----------|----------------|--------|-----------|
| 1. Project Scaffolding | v1.0 | 2/2 | Complete | 2026-03-07 |
| 2. Docker Foundation | v1.0 | 2/2 | Complete | 2026-03-07 |
| 3. Metadata Schema | v1.0 | 2/2 | Complete | 2026-03-08 |
| 4. Provider Abstractions | v1.0 | 2/2 | Complete | 2026-03-08 |
| 5. Hardware Profiles | v1.0 | 2/2 | Complete | 2026-03-08 |
| 6. File Crawling | v1.0 | 3/3 | Complete | 2026-03-09 |
| 7. Web UI Shell | v1.0 | 3/3 | Complete | 2026-03-09 |
| 8. Authentication | v1.0 | 2/2 | Complete | 2026-03-10 |
| 9. Deployment Configs | v1.0 | 2/2 | Complete | 2026-03-10 |
| 10. Schema & Auth Foundation | v2.0 | 4/4 | Complete | 2026-03-11 |
| 11. Content Extraction Engine | 6/7 | Complete    | 2026-03-12 | - |
| 12. Text Indexing Pipeline | 4/4 | Complete    | 2026-03-12 | - |
| 13. Text Search, Query & Frontend | 8/8 | Complete    | 2026-03-12 | - |
| 14. Image & Video Pipeline | 6/6 | Complete    | 2026-03-13 | - |
| 15. Face Pipeline | 6/6 | Complete    | 2026-03-17 | - |
| 16. SSH Source Connector | 3/3 | Complete    | 2026-03-18 | - |
| 17. Multi-User Groups & Admin UI | 3/3 | Complete    | 2026-03-18 | - |
| 18. Integration & Hardening | 3/3 | Complete    | 2026-03-20 | - |
