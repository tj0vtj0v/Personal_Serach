# Project Research Summary

**Project:** PersonalSearch
**Domain:** Self-hosted RAG personal search with multimodal capabilities
**Researched:** 2026-03-06
**Confidence:** MEDIUM

## Executive Summary

PersonalSearch is a self-hosted retrieval-augmented generation (RAG) system for searching personal files across heterogeneous hardware (RTX 4070 Ti, Jetson Xavier, VPS). The dominant pattern for building this type of system is a pipeline-oriented architecture with two distinct workloads: a batch indexing pipeline (GPU-heavy, scheduled) and an interactive query pipeline (latency-sensitive, on-demand). The Python ML ecosystem is the clear choice for the backend, with FastAPI as the API server, Qdrant as the vector database, Ollama for local LLM serving, and sentence-transformers for embeddings. No competitor in the self-hosted space combines text search, OCR, face recognition, and multimodal understanding -- this is the project's key differentiator.

The recommended approach is to build the indexing pipeline first (file crawling, text extraction, chunking, embedding, storage), then layer the query pipeline on top (retrieval, reranking, relevance gating, LLM generation), then the web UI, and finally advanced features like face recognition and multimodal search. This order follows hard dependency chains: there is nothing to search without indexed data, nothing to display without search results. The architecture must enforce strict separation between indexing and query serving to avoid VRAM contention on the 12GB GPU, and must use provider abstractions from day one to support hardware-adaptive deployment.

The top risks are: (1) naive chunking destroying retrieval quality -- file-type-aware chunking strategies must be implemented from the start; (2) embedding model mismatch between indexing and query time silently producing garbage results -- model version tracking must be baked into the metadata schema; (3) VRAM contention crashing the system when embedding, LLM, and face recognition compete for 12GB -- sequential model loading and workload separation are required; and (4) OCR quality variance poisoning the index with garbled text -- confidence scoring and a text-first extraction strategy (OCR only as fallback) mitigate this.

## Key Findings

### Recommended Stack

The stack centers on Python 3.11+ for the backend and ML pipeline, with FastAPI as the async API server and SvelteKit for the frontend. All ML inference runs locally with no cloud dependencies. The embedding layer uses sentence-transformers with `nomic-embed-text-v1.5` as primary model (768-dim) and `all-MiniLM-L6-v2` as fallback for constrained hardware (384-dim), both exportable to ONNX for optimized inference. Qdrant serves as the vector database (chosen over ChromaDB for filtering and scale, over Milvus/Weaviate for lighter footprint). Ollama provides LLM serving with an OpenAI-compatible API, making the backend model-agnostic.

**Core technologies:**
- **FastAPI + Uvicorn:** Async API server -- de facto standard for Python ML-serving APIs, auto-generated OpenAPI docs, websocket support for streaming
- **Qdrant:** Vector storage and ANN search -- Rust-based, fast, supports payload filtering by file type/date/folder alongside vector search, embedded mode for development
- **sentence-transformers:** Embedding model loading and inference -- simple `.encode()` API, ONNX support, cross-encoder reranking included
- **Ollama:** Local LLM serving -- simple model management, GPU auto-detection, OpenAI-compatible API enables future backend swaps
- **InsightFace:** Face detection and embedding -- state-of-the-art ArcFace embeddings, ONNX-based, no heavy framework dependency
- **Surya + Tesseract:** OCR pipeline -- Surya for GPU-accelerated high-quality OCR, Tesseract as CPU fallback
- **PyMuPDF:** PDF text extraction -- fast native extraction without OCR, renders pages to images for OCR fallback
- **SQLite:** Metadata, indexing state, face tags, auth -- zero-config, single-file, sufficient for 100K files
- **SvelteKit + TailwindCSS:** Frontend -- lightweight, fast iteration, adequate for search UI with filters and thumbnails

### Expected Features

**Must have (table stakes):**
- File crawling with smart exclusion patterns (.git, node_modules, __pycache__)
- Text extraction for PDF, DOCX, XLSX, PPTX, TXT, MD, code files
- OCR for images and scanned PDFs
- Local embedding with incremental updates (content hash + mtime tracking)
- Hybrid search (vector + keyword/BM25) with cross-encoder reranking
- LLM-generated answers with source file attribution
- Search filters (file type, folder, date range)
- Web UI with results list and answer panel
- Basic JWT authentication

**Should have (differentiators):**
- Face recognition search ("find all photos of this person") -- no self-hosted competitor does this
- Dual-perspective answers (two LLM responses with different emphasis)
- Relevance gate with web search fallback (SearXNG or DuckDuckGo)
- Inline image thumbnails in results
- Hardware-adaptive model selection per deployment target

**Defer (v2+):**
- Multimodal image understanding via vision LLM (LLaVA/InternVL)
- Visual similarity search (CLIP embeddings)
- Modular source connectors (SharePoint, Confluence, Google Drive)
- Cross-file synthesis for multi-document reasoning

### Architecture Approach

The system follows a pipeline-oriented architecture with two distinct workflows sharing common infrastructure. The indexing pipeline (batch, scheduled) handles file discovery, content extraction, chunking, embedding, and face detection. The query pipeline (interactive, on-demand) handles query embedding, vector search, reranking, relevance gating, optional web fallback, and LLM generation. Both share the vector database (Qdrant), metadata database (SQLite), and embedding model, but must never compete for GPU resources simultaneously. The codebase is a monorepo with internal service boundaries, producing four Docker containers: API server, indexing worker, Qdrant, and Ollama.

**Major components:**
1. **API Gateway (FastAPI)** -- auth, request routing, query pipeline orchestration
2. **Indexing Worker** -- file crawling, text/OCR extraction, chunking, embedding, face detection, scheduled via APScheduler
3. **Vector DB (Qdrant)** -- chunk embedding storage and ANN search with metadata filtering
4. **Metadata DB (SQLite)** -- file tracking, chunk mappings, face tags, indexing state, auth
5. **LLM Server (Ollama)** -- text generation with streaming, OpenAI-compatible API
6. **Web UI (SvelteKit)** -- search interface with filters, results display, face upload

### Critical Pitfalls

1. **Naive chunking destroys retrieval quality** -- Use file-type-aware chunking (code by function boundaries, PDFs by sections, spreadsheets by row groups with headers). Audit 50 random chunks per file type for coherence. Implement parent-child chunk relationships for "small-to-big" retrieval.
2. **Embedding model mismatch between indexing and query** -- Store model identifier and version in metadata DB. Build a startup validation check that refuses to serve queries on mismatch. Pin model versions by hash, not name.
3. **VRAM contention (12GB GPU shared by embedding, LLM, and face recognition)** -- Separate indexing from query serving. Use sequential model loading with a model manager. On Jetson Xavier, use CPU embedding and reserve GPU for LLM only.
4. **OCR quality variance poisons the index** -- Extract embedded text from PDFs first (PyMuPDF), OCR only as fallback. Score OCR output quality and store confidence in metadata. Downrank low-confidence chunks in search.
5. **No incremental update strategy leads to full re-index hell** -- Design metadata schema with content hash, mtime, model version, and chunk IDs from day one. Build the incremental pipeline first; "index all" is just the first run where everything is new.

## Implications for Roadmap

Based on research, suggested phase structure:

### Phase 1: Foundation and Infrastructure

**Rationale:** Every subsequent phase depends on the metadata schema, configuration system, and provider abstractions. Pitfalls research is emphatic: model version tracking, hardware profiles, and the retrieval interface abstraction must exist before any feature code. Getting these wrong has HIGH recovery cost.
**Delivers:** Project scaffolding, metadata DB schema (files, chunks, faces, index_runs tables), provider abstractions (embedding, LLM, vector DB interfaces), hardware profile configuration system, Docker Compose skeleton with GPU passthrough.
**Addresses:** Smart file exclusion patterns, basic auth schema, configuration profiles for 4070 Ti / Xavier / VPS.
**Avoids:** Embedding model mismatch (Pitfall 2), vector DB lock-in (Pitfall 6), heterogeneous deployment chaos (Pitfall 10).

### Phase 2: Indexing Pipeline

**Rationale:** Nothing can be searched until data is indexed. The indexing pipeline is the foundation all search features build on. This phase is the highest-risk for quality -- chunking and OCR quality directly determine search quality downstream.
**Delivers:** File discovery and crawling, text extraction (PDF, DOCX, XLSX, PPTX, TXT, MD, code), OCR pipeline (Surya GPU + Tesseract CPU fallback), file-type-aware chunking with overlap, embedding via sentence-transformers, Qdrant vector storage with metadata payloads, incremental change detection (hash + mtime), scheduled indexing via APScheduler.
**Uses:** sentence-transformers, PyMuPDF, Surya/Tesseract, Qdrant, SQLite, APScheduler.
**Avoids:** Naive chunking (Pitfall 1), OCR quality poisoning (Pitfall 4), no incremental updates (Pitfall 5).

### Phase 3: Query Pipeline and API

**Rationale:** Requires Phase 2 data to search against. The query pipeline is the core value proposition -- embedding queries, retrieving relevant chunks, reranking, and generating LLM answers with source attribution. The relevance gate (deciding if results are good enough before sending to LLM) is the project's key architectural decision.
**Delivers:** Query embedding, vector search with metadata filtering, cross-encoder reranking, relevance gate with configurable thresholds, full content retrieval from filesystem, LLM answer generation via Ollama with streaming (SSE), source file attribution in responses, query logging for threshold tuning.
**Uses:** Qdrant search API, cross-encoder/ms-marco-MiniLM-L-6-v2, Ollama OpenAI-compatible API.
**Avoids:** Relevance threshold miscalibration (Pitfall 7), context window overflow (Pitfall 9).

### Phase 4: Web Interface

**Rationale:** Requires Phase 3 API to exist. The UI is the user-facing layer that makes the system usable beyond CLI testing. Keep it focused: search bar, filters, results with source paths, streaming answer display.
**Delivers:** SvelteKit search UI with filter dropdowns (folder, file type, date range), streaming LLM response display, results list with source file paths, inline image thumbnails, index freshness indicator ("last indexed: X hours ago"), empty state guidance for new users.
**Uses:** SvelteKit, TailwindCSS, FastAPI REST + SSE endpoints.
**Avoids:** UX pitfalls (no scope indicator, raw chunk display, no empty state).

### Phase 5: Advanced Features

**Rationale:** These are differentiators that build on the working end-to-end pipeline. Each can be developed independently. Face recognition and web fallback are the highest-value additions; dual-perspective answers and hardware-adaptive inference are lower effort.
**Delivers:** Face recognition pipeline (InsightFace detection + ArcFace embeddings + suggest-and-confirm tagging UI), web search fallback (SearXNG/DuckDuckGo triggered by relevance gate), dual-perspective LLM answers, hardware-adaptive model selection.
**Uses:** InsightFace, SearXNG/duckduckgo-search, Ollama with different system prompts.
**Avoids:** Face recognition brittleness (Pitfall 8 -- use suggest-and-confirm, not auto-tagging).

### Phase 6: Deployment Hardening

**Rationale:** Containerization should be started early (develop inside containers from Phase 2), but finalized here with production-ready configurations for all three hardware targets, monitoring, and security hardening.
**Delivers:** Production Docker Compose for each hardware target, NVIDIA Container Toolkit setup for Linux/WSL2/Jetson, Caddy/nginx reverse proxy with TLS, health checks, log aggregation, backup/restore for Qdrant snapshots and SQLite.
**Avoids:** GPU passthrough incompatibilities across platforms, exposed services without auth.

### Phase Ordering Rationale

- **Foundation before features:** Provider abstractions and metadata schema prevent the highest-cost pitfalls (embedding mismatch, vector DB lock-in, no incremental updates). Recovery from these mistakes requires full re-indexing.
- **Indexing before query:** Hard dependency -- there is nothing to search without indexed data. The indexing pipeline can be validated independently by inspecting stored chunks and embeddings.
- **Query before UI:** The API must exist before the frontend can consume it. API-first development enables CLI/curl testing before investing in UI work.
- **Advanced features last:** Face recognition, web fallback, and dual-perspective answers are additive -- they don't change the core data flow, they add parallel retrieval and generation paths. Each is independently valuable and independently testable.
- **Containerization throughout:** Start developing in containers from Phase 2, but finalize production configs after all features are integrated.

### Research Flags

Phases likely needing deeper research during planning:
- **Phase 2 (Indexing Pipeline):** File-type-aware chunking strategies need research per format (especially code AST splitting, spreadsheet row-group handling, PDF section detection). OCR model selection may have evolved since training data cutoff.
- **Phase 5 (Advanced Features):** Face recognition at personal scale has known brittleness. InsightFace API and optimal detection/recognition model pairing need validation. Web search fallback API stability (SearXNG vs DuckDuckGo) needs current verification.
- **Phase 6 (Deployment):** Jetson Xavier container setup with JetPack/l4t base images is poorly documented and version-sensitive. GPU passthrough on WSL2 may have changed.

Phases with standard patterns (skip research-phase):
- **Phase 1 (Foundation):** FastAPI project scaffolding, SQLite schema design, Pydantic models, Docker Compose basics -- all well-documented with established patterns.
- **Phase 3 (Query Pipeline):** RAG retrieval + reranking + LLM generation is the most documented pattern in the AI ecosystem. Cross-encoder reranking and Ollama integration have extensive examples.
- **Phase 4 (Web Interface):** SvelteKit search UI with TailwindCSS is straightforward frontend work. SSE streaming display is well-documented.

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | MEDIUM-HIGH | Core choices (FastAPI, Qdrant, Ollama, sentence-transformers, InsightFace) are well-established. Version numbers unverified against current PyPI -- pin after checking. |
| Features | MEDIUM | Feature landscape based on competitor analysis through early 2025. Competitors may have added features since. Core table stakes and differentiators are stable. |
| Architecture | MEDIUM-HIGH | Pipeline-oriented RAG architecture is the dominant pattern. Component boundaries and data flow are well-established. Scalability claims for 10K-100K files are well within known limits. |
| Pitfalls | MEDIUM | Pitfalls drawn from community experience through early 2025. All are well-known failure modes in RAG systems. No novel or speculative warnings. |

**Overall confidence:** MEDIUM -- architectural patterns and technology choices are solid. Main uncertainty is in specific library versions and API details that may have shifted. Verify versions before implementation.

### Gaps to Address

- **Library version verification:** All version numbers are from training data (early 2025). Run `pip install --dry-run` against current PyPI before pinning requirements.txt.
- **Surya OCR maturity:** Surya was actively developing in 2024-2025. Current API, model quality, and ONNX export support need verification. If Surya has regressed or changed significantly, Tesseract-only is a viable fallback.
- **Qdrant embedded mode on Jetson Xavier:** Qdrant is Rust-based and should compile for ARM64, but actual Jetson deployment is unverified. Test early.
- **Ollama on Jetson Xavier:** Ollama supports ARM64 Linux but JetPack CUDA compatibility needs testing. The alternative is running llama.cpp directly.
- **BM25/keyword search integration with Qdrant:** Qdrant added full-text search capabilities, but the exact API for hybrid (vector + BM25) search needs current documentation review.
- **Cross-encoder model on constrained hardware:** The recommended `cross-encoder/ms-marco-MiniLM-L-6-v2` is small (22MB) but CPU inference speed on Jetson Xavier needs benchmarking.
- **Relevance threshold calibration:** No empirical data exists yet. Must build a 20-30 query evaluation set once indexing is working and tune thresholds empirically.

## Sources

### Primary (HIGH confidence)
- FastAPI, Qdrant, Ollama, sentence-transformers, InsightFace -- established projects with extensive documentation and community usage
- RAG architecture patterns from LangChain, LlamaIndex, Haystack reference architectures
- Docker Compose and NVIDIA Container Toolkit documentation

### Secondary (MEDIUM confidence)
- Anthropic training data through early 2025 -- all technology recommendations and version numbers
- Competitor analysis (Khoj, Danswer/Onyx, AnythingLLM, Rewind.ai) based on training data knowledge
- Surya OCR, SearXNG -- newer projects with less established track records

### Tertiary (LOW confidence)
- Specific version numbers for all packages -- unverified against current PyPI/npm
- Jetson Xavier deployment specifics -- based on general ARM64/JetPack knowledge, not tested
- BM25 hybrid search in Qdrant -- feature was emerging, API may have changed

---
*Research completed: 2026-03-06*
*Ready for roadmap: yes*
