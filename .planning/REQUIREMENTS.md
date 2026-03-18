# Requirements: PersonalSearch v2.0

**Defined:** 2026-03-11
**Core Value:** Find any file or piece of information across all your drives instantly through natural language, with full source traceability and visual context — without relying on cloud services.

## v2.0 Requirements

Requirements for v2.0 Full Search milestone. Continues from v1.0 validated requirements (all v1.0 requirements are complete — see MILESTONES.md).

### Foundation

- [x] **FOUND-01**: Admin can create the DB schema migration that adds sources, users, groups, user_groups, source_groups, faces, and embedding_model_versions tables alongside new columns on files and chunks
- [x] **FOUND-02**: User can log in with DB-backed credentials verified with Argon2id (replacing single-user env var auth)
- [x] **FOUND-03**: Admin can create, edit, and deactivate user accounts via API
- [x] **FOUND-04**: Admin can create groups and assign users to groups via API
- [x] **FOUND-05**: Admin can register source paths (local or SSH) and assign them to users or groups via API

### Extraction

- [x] **EXTR-01**: System can extract text from PDF files (including embedded images extracted separately)
- [x] **EXTR-02**: System can extract text from DOCX, XLSX, and PPTX files
- [x] **EXTR-03**: System can extract text from plain text, Markdown, and code files
- [x] **EXTR-04**: System can OCR images and scanned PDFs (Surya GPU primary, Tesseract CPU fallback); triggers OCR for text-layer PDFs with quality score below 0.4
- [x] **EXTR-05**: System applies file-type-aware chunking (PDF by page/section, code by function, XLSX by row group, PPTX slide-per-chunk, prose by 512-token recursive split)
- [x] **EXTR-06**: System generates CLIP semantic embeddings for all images (including images extracted from documents)
- [x] **EXTR-07**: System extracts keyframes from video clips (minimum 3 frames; 1 frame per minute for clips longer than 3 minutes; maximum clip length 10 minutes)
- [x] **EXTR-08**: System runs face detection and generates ArcFace embeddings for all faces found in images and video frames

### Indexing Pipeline

- [x] **INDX-01**: Indexer service runs the full 9-stage pipeline (discovery → extraction → OCR → CLIP embedding → face detection → chunking → text embedding → vector upsert → metadata upsert) as a separate offline service
- [x] **INDX-02**: DB stores file path + metadata + vector collection references only — no raw content; content is re-read from disk at query time
- [x] **INDX-03**: User can trigger a manual index run via API (per source or all sources)
- [x] **INDX-04**: Indexer runs on a configurable schedule (APScheduler, default interval configurable per source)
- [x] **INDX-05**: Indexer performs incremental indexing — only processes files changed since last run (hash + mtime, extended to all new file types)
- [x] **INDX-06**: Indexer exposes a health/status endpoint showing per-source progress, last run time, file counts, and error log

### Query Pipeline

- [x] **QURY-01**: User can search by text query using hybrid search (dense vector + BM25 sparse + RRF fusion + CrossEncoder reranking over top-20 candidates)
- [x] **QURY-02**: System applies a relevance gate — falls back to web search when local retrieval score is below threshold
- [x] **QURY-03**: System assembles LLM context using full file content if it fits in the context window, otherwise ±5 pages around the matched chunk plus the first and last 5 pages of the document
- [x] **QURY-04**: User sees dual-perspective LLM answers streamed via SSE from real Ollama (replacing stub streaming animation)
- [x] **QURY-05**: User can search images by text description (e.g. "sunset over mountains") and get matching images via CLIP semantic search
- [x] **QURY-06**: User can find images visually similar to a query image (image-to-image CLIP search)
- [x] **QURY-07**: User can search for a person by name and see all images/frames containing that person
- [x] **QURY-08**: User can upload a face photo to find all matching images/frames of that person

### Face Pipeline

- [x] **FACE-01**: System clusters detected face embeddings into groups representing distinct people
- [x] **FACE-02**: User can review face clusters in a tagging UI, confirm or reject cluster members, and assign a name to a cluster
- [x] **FACE-03**: User can search for a person by their assigned name and retrieve all images containing that person
- [x] **FACE-04**: System persists face name tags across re-index runs (name assignments survive new indexing without re-confirmation)

### Source Connectors

- [x] **SRCS-01**: Indexer can index files from local filesystem paths via a LocalSourceConnector
- [x] **SRCS-02**: Indexer can pull files from remote hosts via SSH/SFTP and process them through the local indexing pipeline (SSHSourceConnector using paramiko)
- [x] **SRCS-03**: Each source records which machine it belongs to (hostname), enabling per-machine path tracking in the UI

### Frontend

- [x] **UI-01**: All stub/mock data removed from SvelteKit UI — every component uses real API responses
- [x] **UI-02**: Search results display real files from the Qdrant index with correct metadata, snippets, and source paths
- [x] **UI-03**: LLM answer panel streams real Ollama responses for each query
- [x] **UI-04**: User can add, edit, and remove indexed source paths (local or SSH) from the directory manager page
- [x] **UI-05**: User can trigger an index run and see live progress and status per source
- [x] **UI-06**: User can review face clusters, assign names, and confirm/reject cluster members from the face tagging page
- [x] **UI-07**: Admin can manage users, groups, and source visibility from the admin page
- [x] **UI-08**: User can click a result to open the file's folder in Windows Explorer (local file opener via custom protocol or subprocess)
- [x] **UI-09**: Filter panel is wired to real source paths and file types from the index

### Multi-User Access Control

- [x] **USER-01**: Search results are filtered so each user only sees files from sources they have access to
- [x] **USER-02**: Admin can mark a source as public (visible to all authenticated users) or restrict it to specific users or groups
- [x] **USER-03**: Visibility enforcement is applied at the query layer via Qdrant payload filtering (not per-user collections)

## v3 Requirements

Deferred to future milestone. Tracked but not in current roadmap.

### API & Integrations

- **API-01**: REST API for programmatic search (headless access)
- **API-02**: Browser extension — search personal files from browser address bar
- **API-03**: Webhook notifications when new files matching a saved search are indexed

### Advanced Search

- **SRCH-01**: Saved searches / watchlists with configurable alerts
- **SRCH-02**: Audio/video transcription (Whisper) — index spoken content
- **SRCH-03**: EXIF/GPS metadata extraction + map view for geotagged photos
- **SRCH-04**: Duplicate file detection across sources

### Enterprise

- **ENT-01**: LDAP/SSO integration — security audit required before implementation
- **ENT-02**: Audit log — who searched what, when

## Out of Scope

| Feature | Reason |
|---------|--------|
| Real-time file watching | Scheduled scans sufficient; inotify is platform-specific and unreliable on external drives |
| Per-user Qdrant collections | Storage explodes with user count; payload filtering achieves the same isolation |
| Full document content in DB | Stale copies, doubles storage; re-reading from disk at query time is the correct pattern |
| Video content > 10 minutes | High storage/compute cost; frame-per-minute already provides sufficient coverage for typical clips |
| Scene-change detection (TransNetV2) | Adds significant complexity for marginal gain over fixed-interval keyframe sampling |
| Mobile native app / PWA | Responsive web UI works on mobile browsers |
| Building a custom LLM | Ollama local models are sufficient |
| Custom embedding model training | Pretrained CLIP and nomic-embed work well enough |
| Chat history / conversation threads | Stateless query model is appropriate for personal search |
| Enterprise auth (LDAP/SSO) | Requires dedicated security audit before commercialization |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| FOUND-01 | Phase 10 | Complete |
| FOUND-02 | Phase 10 | Complete |
| FOUND-03 | Phase 10 | Complete |
| FOUND-04 | Phase 10 | Complete |
| FOUND-05 | Phase 10 | Complete |
| EXTR-01 | Phase 11 | Complete |
| EXTR-02 | Phase 11 | Complete |
| EXTR-03 | Phase 11 | Complete |
| EXTR-04 | Phase 11 | Complete |
| EXTR-05 | Phase 11 | Complete |
| EXTR-06 | Phase 14 | Complete |
| EXTR-07 | Phase 14 | Complete |
| EXTR-08 | Phase 15 | Complete |
| INDX-01 | Phase 12 | Complete |
| INDX-02 | Phase 12 | Complete |
| INDX-03 | Phase 12 | Complete |
| INDX-04 | Phase 12 | Complete |
| INDX-05 | Phase 12 | Complete |
| INDX-06 | Phase 12 | Complete |
| QURY-01 | Phase 13 | Complete |
| QURY-02 | Phase 13 | Complete |
| QURY-03 | Phase 13 | Complete |
| QURY-04 | Phase 13 | Complete |
| QURY-05 | Phase 14 | Complete |
| QURY-06 | Phase 14 | Complete |
| QURY-07 | Phase 15 | Complete |
| QURY-08 | Phase 15 | Complete |
| FACE-01 | Phase 15 | Complete |
| FACE-02 | Phase 15 | Complete |
| FACE-03 | Phase 15 | Complete |
| FACE-04 | Phase 15 | Complete |
| SRCS-01 | Phase 12 | Complete |
| SRCS-02 | Phase 16 | Complete |
| SRCS-03 | Phase 12 | Complete |
| UI-01 | Phase 13 | Complete |
| UI-02 | Phase 13 | Complete |
| UI-03 | Phase 13 | Complete |
| UI-04 | Phase 13 | Complete |
| UI-05 | Phase 13 | Complete |
| UI-06 | Phase 15 | Complete |
| UI-07 | Phase 17 | Complete |
| UI-08 | Phase 13 | Complete |
| UI-09 | Phase 13 | Complete |
| USER-01 | Phase 10 | Complete |
| USER-02 | Phase 17 | Complete |
| USER-03 | Phase 17 | Complete |

**Coverage:**
- v2.0 requirements: 46 total
- Mapped to phases: 46
- Unmapped: 0 ✓

**Phase distribution:**
- Phase 10 (Schema & Auth Foundation): FOUND-01, FOUND-02, FOUND-03, FOUND-04, FOUND-05, USER-01 — 6 requirements
- Phase 11 (Content Extraction Engine): EXTR-01, EXTR-02, EXTR-03, EXTR-04, EXTR-05 — 5 requirements
- Phase 12 (Text Indexing Pipeline): INDX-01, INDX-02, INDX-03, INDX-04, INDX-05, INDX-06, SRCS-01, SRCS-03 — 8 requirements
- Phase 13 (Text Search, Query & Frontend Wiring): QURY-01, QURY-02, QURY-03, QURY-04, UI-01, UI-02, UI-03, UI-04, UI-05, UI-08, UI-09 — 11 requirements
- Phase 14 (Image & Video Pipeline): EXTR-06, EXTR-07, QURY-05, QURY-06 — 4 requirements
- Phase 15 (Face Pipeline): EXTR-08, FACE-01, FACE-02, FACE-03, FACE-04, QURY-07, QURY-08, UI-06 — 8 requirements
- Phase 16 (SSH Source Connector): SRCS-02 — 1 requirement
- Phase 17 (Multi-User Groups & Admin UI): USER-02, USER-03, UI-07 — 3 requirements
- Phase 18 (Integration & Hardening): cross-cutting validation only — 0 new requirements

---
*Requirements defined: 2026-03-11*
*Last updated: 2026-03-11 after v2.0 roadmap creation — traceability corrected (UI-07, USER-02, USER-03 moved to Phase 17; total corrected to 46)*
