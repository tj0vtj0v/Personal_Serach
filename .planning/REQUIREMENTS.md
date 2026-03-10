# Requirements: PersonalSearch

**Defined:** 2026-03-06
**Core Value:** Find any file or piece of information across all your drives instantly through natural language, with full source traceability and visual context — without relying on cloud services.

## v1 Requirements

Requirements for infrastructure-first MVP. Each maps to roadmap phases.

### Infrastructure

- [x] **INFRA-01**: Project scaffolding with Python/FastAPI backend and SvelteKit frontend
- [x] **INFRA-02**: Docker Compose skeleton with GPU passthrough for all targets (Windows 4070 Ti, Jetson Xavier, VPS)
- [x] **INFRA-03**: Metadata DB schema (SQLite) with files, chunks, index_runs tables
- [x] **INFRA-04**: Provider abstraction interfaces (embedding, LLM, vector DB) for swappable backends
- [x] **INFRA-05**: Hardware profile configuration with auto-detection (GPU type, VRAM, CPU cores)
- [x] **INFRA-06**: Embedding model version tracking in metadata schema (startup mismatch check)

### Crawling

- [x] **CRAWL-01**: File discovery across configured drives/paths with recursive traversal
- [x] **CRAWL-02**: Smart file exclusion patterns (.git, IDE configs, __pycache__, node_modules, build artifacts)
- [x] **CRAWL-03**: Incremental change detection via content hash + mtime comparison
- [x] **CRAWL-04**: Deleted file cleanup — remove chunks for files no longer present on disk

### Search Interface

- [x] **UI-01**: SvelteKit web UI with search bar, results panel, and answer display area
- [x] **UI-02**: Filter controls for folder path, file type, and date range
- [x] **UI-03**: Inline image thumbnail previews in search results
- [x] **UI-04**: Streaming LLM response display via SSE (Server-Sent Events)
- [x] **UI-05**: Source file paths displayed with every result (copyable)
- [x] **UI-06**: Dual-perspective answer display — two LLM responses with different angles side by side

### Authentication

- [x] **AUTH-01**: JWT-based authentication with configurable user accounts
- [x] **AUTH-02**: Login/logout flow with session persistence

### Deployment

- [x] **DEPLOY-01**: Docker Compose configurations for Windows (4070 Ti), Jetson Xavier, and VPS targets
- [x] **DEPLOY-02**: Hardware-adaptive model selection — auto-select embedding/LLM model size based on available GPU/VRAM
- [x] **DEPLOY-03**: Health check endpoints for all services (API, Qdrant, Ollama)

## v2 Requirements

Deferred to after MVP validation. Tracked but not in current roadmap.

### Text Extraction

- **EXTRACT-01**: Text extraction from PDF documents (native text + OCR fallback)
- **EXTRACT-02**: Text extraction from Office documents (DOCX, XLSX, PPTX)
- **EXTRACT-03**: Text extraction from plain text, markdown, and code files
- **EXTRACT-04**: File-type-aware chunking (code by functions, PDFs by sections, spreadsheets by row groups)

### OCR

- **OCR-01**: GPU-accelerated OCR for images (Surya primary, Tesseract fallback)
- **OCR-02**: OCR for scanned PDF pages
- **OCR-03**: OCR quality/confidence scoring stored in metadata

### Advanced Search

- **SEARCH-01**: Hybrid search combining vector similarity and BM25 keyword matching
- **SEARCH-02**: Cross-encoder reranking for improved result quality
- **SEARCH-03**: Relevance gate — evaluate retrieval quality before LLM generation
- **SEARCH-04**: Web search fallback (SearXNG/DuckDuckGo) when local results insufficient

### Image Intelligence

- **IMG-01**: Face detection and embedding via InsightFace/ArcFace
- **IMG-02**: Face tagging UI — suggest-and-confirm workflow for labeling known people
- **IMG-03**: Search by face (upload photo or search by tagged name)
- **IMG-04**: Multimodal LLM support for visual reasoning about image content
- **IMG-05**: Visual similarity search via CLIP embeddings

### Extensibility

- **EXT-01**: Modular source connector interface
- **EXT-02**: SharePoint connector
- **EXT-03**: Confluence connector
- **EXT-04**: Google Drive connector

## Out of Scope

| Feature | Reason |
|---------|--------|
| Video content indexing | Massive compute/storage cost, not needed for personal file search |
| Real-time file watching | Unreliable across OS/drives, scheduled scans sufficient |
| Multi-tenant permissions | Small trusted team, basic auth is enough |
| Mobile native app | Responsive web UI works on mobile browsers |
| Custom embedding model training | Pretrained models (nomic-embed, MiniLM) work well enough |
| Chat history / conversation threads | Personal search is stateless lookup, not extended conversation |
| Plugin marketplace | Premature — document connector interface for self-extension |

## Traceability

Which phases cover which requirements. Updated during roadmap creation.

| Requirement | Phase | Status |
|-------------|-------|--------|
| INFRA-01 | Phase 1: Project Scaffolding | Complete |
| INFRA-02 | Phase 2: Docker Foundation | Complete |
| INFRA-03 | Phase 3: Metadata Schema | Complete |
| INFRA-04 | Phase 4: Provider Abstractions | Complete |
| INFRA-05 | Phase 5: Hardware Profiles | Complete |
| INFRA-06 | Phase 3: Metadata Schema | Complete |
| CRAWL-01 | Phase 6: File Crawling | Complete |
| CRAWL-02 | Phase 6: File Crawling | Complete |
| CRAWL-03 | Phase 6: File Crawling | Complete |
| CRAWL-04 | Phase 6: File Crawling | Complete |
| UI-01 | Phase 7: Web UI Shell | Complete |
| UI-02 | Phase 7: Web UI Shell | Complete |
| UI-03 | Phase 7: Web UI Shell | Complete |
| UI-04 | Phase 7: Web UI Shell | Complete |
| UI-05 | Phase 7: Web UI Shell | Complete |
| UI-06 | Phase 7: Web UI Shell | Complete |
| AUTH-01 | Phase 8: Authentication | Complete |
| AUTH-02 | Phase 8: Authentication | Complete |
| DEPLOY-01 | Phase 9: Deployment Configs | Complete |
| DEPLOY-02 | Phase 5: Hardware Profiles | Complete |
| DEPLOY-03 | Phase 9: Deployment Configs | Complete |

**Coverage:**
- v1 requirements: 21 total
- Mapped to phases: 21
- Unmapped: 0

---
*Requirements defined: 2026-03-06*
*Last updated: 2026-03-06 after roadmap creation*
