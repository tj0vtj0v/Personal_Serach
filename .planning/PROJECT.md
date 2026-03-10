# PersonalSearch

## What This Is

A modular, self-hosted RAG-based search system that indexes all personal files across drives (documents, code, images, spreadsheets, etc.) and provides an intelligent search interface powered by a local LLM. v1.0 shipped the complete infrastructure foundation: monorepo scaffold, Docker Compose with GPU passthrough, SQLite metadata DB, swappable provider interfaces, hardware auto-detection, file crawler, SvelteKit web UI shell, JWT authentication, and per-target deployment configs. v2 will add text extraction, embeddings, and real search.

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

- [ ] Text extraction from documents (PDF, DOCX, XLSX, PPTX, plain text, code, markdown)
- [ ] GPU-accelerated OCR for images and scanned PDFs (Surya primary, Tesseract fallback)
- [ ] File-type-aware chunking (code by functions, PDFs by sections, spreadsheets by row groups)
- [ ] Local embedding pipeline wired to Qdrant vector DB via existing provider interfaces
- [ ] Hybrid search: vector similarity + BM25 keyword matching with cross-encoder reranking
- [ ] Relevance gate before LLM generation — fallback to web search when local retrieval insufficient
- [ ] Real LLM query answering via Ollama (replacing stub streaming animation)
- [ ] Face detection and embedding (InsightFace/ArcFace) with tagging UI and face-based search
- [ ] Multimodal LLM support for visual reasoning about images

### Out of Scope

- Video content indexing — high storage/compute cost, not needed now
- Real-time file watching — scheduled scans are sufficient for now
- Multi-tenant permission isolation — small trusted team, basic auth is enough
- Mobile app — web UI accessible from any device
- Building a custom LLM — using existing local models via Ollama or alternatives
- Custom embedding model training — pretrained models (nomic-embed, MiniLM) work well enough
- Chat history / conversation threads — personal search is stateless lookup, not extended conversation

## Context

- **Shipped v1.0:** Infrastructure foundation complete (~3,143 LOC: 1,929 Python + 1,214 Svelte/TS)
- **Current state:** Deployable stack with file crawler and UI shell — no actual search yet (all UI uses stub data)
- **Tech stack:** FastAPI + SvelteKit 5 + SQLite + Qdrant + Ollama + Docker Compose + uv
- **Hardware:** Windows PC with RTX 4070 Ti (12GB), Jetson Xavier, or VPS (all supported in v1.0 compose overlays)
- **Next:** v2.0 will wire text extraction → chunking → embedding → Qdrant → real search
- Qdrant on Jetson Xavier (ARM64) and Ollama JetPack compatibility still unverified in real deployment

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

---
*Last updated: 2026-03-10 after v1.0 milestone*
