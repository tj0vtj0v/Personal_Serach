# PersonalSearch

## What This Is

A modular, self-hosted RAG-based search system that indexes all personal files across drives (documents, code, images, spreadsheets, videos) and provides an intelligent search interface powered by a local LLM. v1.0 shipped the complete infrastructure foundation. v2.0 wires the full pipeline: text extraction, OCR, image/video/face embeddings, hybrid search, real LLM answering, multi-user profiles with group-based access control, SSH remote source support, and a frontend directory manager — turning the shell into a fully functional system.

## Current Milestone: v2.0 Full Search

**Goal:** Deliver a fully functional, locally-running personal search system — real indexing pipeline, real search, real results, multi-user access control, and a UI to manage it all.

**Target features:**
- Remove all mock/stub data — wire every UI component to real backend APIs
- Two-pipeline architecture: Indexer service (offline) + Query service (real-time), separate concerns
- Full content extraction: text docs, OCR images/scanned PDFs, CLIP image embeddings, video frame extraction, face detection/tagging
- Hybrid search: vector + BM25 + cross-encoder reranking, real Ollama LLM answers
- SSH remote source connector — pull files from remote hosts, index locally
- Frontend directory manager — add/remove paths, trigger indexing, view status
- Multi-user profiles + groups with path/collection visibility control
- Local file opener — results link to Windows Explorer

## Core Value

Find any file or piece of information across all your drives instantly through natural language, with full source traceability and visual context — without relying on cloud services.

## Requirements

### Validated

- ✓ Project scaffolding with Python/FastAPI backend and SvelteKit frontend — v1.0
- ✓ Docker Compose skeleton with GPU passthrough for all targets (Windows 4070 Ti, Jetson Xavier, VPS) — v1.0
- ✓ Metadata DB schema (SQLite) with files, chunks, index_runs tables — v1.0
- ✓ Provider abstraction interfaces (embedding, LLM, vector DB) for swappable backends — v1.0
- ✓ Hardware profile configuration with auto-detection (GPU type, VRAM, CPU cores) — v1.0
- ✓ Embedding model version tracking in metadata schema (startup mismatch check) — v1.0
- ✓ File discovery across configured drives/paths with recursive traversal — v1.0
- ✓ Smart file exclusion patterns (.git, IDE configs, __pycache__, node_modules, build artifacts) — v1.0
- ✓ Incremental change detection via content hash + mtime comparison — v1.0
- ✓ Deleted file cleanup — remove chunks for files no longer present on disk — v1.0
- ✓ SvelteKit web UI with search bar, results panel, and answer display area — v1.0
- ✓ Filter controls for folder path, file type, and date range — v1.0
- ✓ Inline image thumbnail previews in search results — v1.0
- ✓ Streaming LLM response display via SSE simulation — v1.0
- ✓ Source file paths displayed with every result (copyable) — v1.0
- ✓ Dual-perspective answer display — two LLM responses side by side — v1.0
- ✓ JWT-based authentication with configurable user accounts — v1.0
- ✓ Login/logout flow with session persistence — v1.0
- ✓ Docker Compose configurations for Windows (4070 Ti), Jetson Xavier, and VPS targets — v1.0
- ✓ Hardware-adaptive model selection — auto-select embedding/LLM model size based on GPU/VRAM — v1.0
- ✓ Health check endpoints for all services (API, Qdrant, Ollama) — v1.0

### Active

- [ ] Remove all stub/mock data — wire every frontend component to real backend APIs
- [ ] Text extraction: PDF, DOCX, XLSX, PPTX, plain text, code, markdown
- [ ] Embedded images inside documents extracted and processed independently
- [ ] GPU-accelerated OCR for images and scanned PDFs (Surya primary, Tesseract fallback)
- [ ] File-type-aware chunking (code by functions, PDFs by sections, spreadsheets by row groups)
- [ ] CLIP-based image semantic embeddings — searchable by concept/description
- [ ] Video key-frame extraction: min 3 frames per clip, 1 frame/min for clips up to 10 min
- [ ] Face detection + embedding (InsightFace/ArcFace) with name tagging UI and face-based search
- [ ] Image similarity search — "find images similar to this"
- [ ] Local embedding pipeline wired to Qdrant vector DB via existing provider interfaces
- [ ] DB stores path + metadata + vector refs only — no content; full file loaded at query time
- [ ] Hybrid search: vector + BM25 + cross-encoder reranking
- [ ] LLM context strategy: full file if fits in context, else ±5 pages around match + first/last 5 pages
- [ ] Relevance gate before LLM generation — web search fallback when local retrieval insufficient
- [ ] Real LLM query answering via Ollama (replacing stub streaming animation)
- [ ] SSH/SFTP remote source connector — pull files from remote hosts, index locally
- [ ] Frontend directory manager: add/remove paths (local + SSH), trigger indexing, view status per path
- [ ] Multi-user profiles + groups with per-path/collection visibility control
- [ ] Admin UI for user and group management
- [ ] Local file opener — result links open file location in Windows Explorer

### Out of Scope

- Real-time file watching — scheduled scans sufficient for now
- Mobile app — web UI accessible from any device
- Building a custom LLM — using existing local models via Ollama
- Custom embedding model training — pretrained models (nomic-embed, CLIP) work well enough
- Chat history / conversation threads — personal search is stateless lookup, not extended conversation
- REST API / browser extension — planned for v3
- Enterprise auth (LDAP/SSO) — deferred; security audit required before commercialization

## Context

- **Shipped v1.0:** Infrastructure foundation complete (~3,143 LOC: 1,929 Python + 1,214 Svelte/TS)
- **Current state v2.0 start:** Deployable stack with file crawler and UI shell — all UI uses stub data, no real search
- **Tech stack:** FastAPI + SvelteKit 5 + SQLite + Qdrant + Ollama + Docker Compose + uv
- **New in v2.0:** CLIP (image embeddings), InsightFace/ArcFace (face), Surya (OCR), cross-encoder reranker, SSH source connector
- **Hardware:** Windows PC with RTX 4070 Ti (12GB), Jetson Xavier, or VPS (all targets supported)
- Qdrant on Jetson Xavier (ARM64) and Ollama JetPack compatibility still unverified in real deployment
- Auth will need upgrading from plaintext password to hashed credentials to support multi-user properly

## Constraints

- **Local-first**: All embedding and core search must work offline without cloud dependencies
- **Lightweight storage**: Store embeddings + file references, not file content in DB
- **Hardware range**: Must run on both 4070 Ti (12GB) and Jetson Xavier (constrained)
- **Modularity**: Source connectors, embedding models, and LLM backends must be swappable
- **Scalability**: Architecture must support adding new file sources and deployment targets without rewrites

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Local embedding over cloud APIs | Privacy, offline capability, no recurring costs | ✓ Good — provider abstraction ready for any local model |
| Scheduled indexing over file watcher | Simpler, reliable across OS/drives, sufficient for use case | ✓ Good — CrawlService + POST /api/crawl deployed |
| Custom web UI over Open WebUI | Tailored search UX with filters, face search, dual answers | ✓ Good — SvelteKit shell fully built, ready to wire |
| Two-perspective answer generation | Surfaces different interpretations, reduces tunnel vision | ✓ Good — DualAnswerLayout component complete |
| Relevance check before LLM generation | Avoids hallucination from poor retrieval, triggers web fallback | — Pending (v2 implementation) |
| Containerized deployment | Portable across Windows/Xavier/VPS without environment issues | ✓ Good — all three targets deployable via scripts/deploy.sh |
| Infrastructure-first MVP (no search in v1) | Build solid foundation before adding search complexity | ✓ Good — clean separation; v2 can focus purely on search pipeline |
| uv workspace with no [project] at root | Avoids uv sync errors with workspace members | ✓ Good — established pattern throughout project |
| SQLAlchemy 2.0 sync engine | No concurrent async workload at this stage | ✓ Good — simpler, consistent with TDD approach |
| httpOnly SameSite=lax cookie for JWT | Prevents XSS token theft, allows top-level navigation | ✓ Good — verified across browser refresh and tab close |
| @runtime_checkable Protocols for providers | Structural typing, no mandatory subclassing | ✓ Good — mock providers used in tests without inheritance |
| Plaintext AUTH_PASSWORD (not Argon2id) | Argon2id hash setup added friction for single-user personal tool | ⚠️ Revisit — if team grows or tool becomes shared, upgrade to hashed creds |
| Two-pipeline architecture (indexer + query) | Clean separation: indexer runs offline on schedule, query service handles real-time requests | — Pending |
| No content in DB — path + metadata only | Lightweight storage; actual file content re-read at query time from disk/SSH | — Pending |
| LLM context strategy: full file or ±5 pages | Full file if fits in context window; ±5 pages around match + first/last 5 for large files | — Pending |
| CLIP for image embeddings | Industry-standard vision-language model for concept-searchable image indexing | — Pending |
| SSH as source connector (not a separate indexer) | Files pulled to local pipeline for processing; single indexer codebase, multiple source adapters | — Pending |
| Video frame extraction (min 3, 1/min) | Enough frames for semantic coverage without excessive storage overhead | — Pending |
| Upgrade auth to hashed credentials for multi-user | Plaintext acceptable for single user; multi-user requires proper credential hashing (Argon2id) | — Pending |

---
*Last updated: 2026-03-11 after v2.0 milestone start*
