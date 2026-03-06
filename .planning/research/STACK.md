# Technology Stack

**Project:** PersonalSearch
**Researched:** 2026-03-06
**Verification note:** WebSearch, Bash, and WebFetch were unavailable during research. All recommendations are based on training data (through early 2025). Versions should be verified against PyPI/npm before implementation. Confidence levels reflect this limitation.

---

## Recommended Stack

### Language & Runtime

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| Python | 3.11+ | Backend, indexing pipeline, ML models | Dominant ML ecosystem. 3.11 for performance; 3.12+ acceptable but verify CUDA lib compat | HIGH |
| Node.js / TypeScript | 20 LTS | Web UI frontend tooling | Only for frontend build if using React/Svelte; Python serves API | HIGH |

**Why Python 3.11 over 3.12+:** CUDA libraries (PyTorch, ONNX Runtime) historically lag on latest Python by 3-6 months. Pin to 3.11 for guaranteed compatibility with all ML dependencies. Upgrade once confirmed.

---

### Core Framework (API Server)

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| FastAPI | ~0.110+ | REST API server | Async-native, OpenAPI docs auto-generated, websocket support for streaming LLM responses, Pydantic v2 validation. De facto standard for Python ML-serving APIs | HIGH |
| Uvicorn | ~0.29+ | ASGI server | Production-grade async server for FastAPI | HIGH |

**Not:** Flask (sync-only, no native async), Django (overkill ORM/admin for this use case), LangServe (too coupled to LangChain).

---

### Embedding Models (Local)

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| sentence-transformers | ~3.0+ | Embedding model loading and inference | Hugging Face standard. Wraps transformers with simple `.encode()` API. Supports ONNX/quantized models | HIGH |
| Model: `all-MiniLM-L6-v2` | — | Default text embedding (384-dim) | Fast, small (80MB), good quality for retrieval. Fits easily on Jetson Xavier | HIGH |
| Model: `nomic-embed-text-v1.5` | — | Higher quality text embedding (768-dim) | Better retrieval quality than MiniLM, Matryoshka support (truncate dims), open license. Use on 4070 Ti | MEDIUM |
| ONNX Runtime | ~1.17+ | Optimized inference | 2-4x faster inference than PyTorch for embeddings, lower memory. Critical for Jetson Xavier | HIGH |

**Strategy:** Use `nomic-embed-text-v1.5` as primary (768-dim), with `all-MiniLM-L6-v2` as fallback for constrained hardware. Both support ONNX export. The embedding model MUST be swappable via config -- store model name alongside embeddings so re-indexing can be triggered on model change.

**Not:** OpenAI embeddings (cloud dependency), Cohere embeddings (cloud), `text-embedding-3-small` (cloud). Also avoid LangChain's embedding wrappers -- they add abstraction with no value over direct sentence-transformers usage.

**Not:** `instructor-xl` or `e5-large-v2` -- larger models with marginal quality gains that don't justify 4x memory on constrained hardware.

---

### Vector Database

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| Qdrant | ~1.9+ | Vector storage and ANN search | Rust-based, fast, runs as single binary or Docker container. Supports filtering (by path, date, file type) natively alongside vector search. Persistent on disk. REST + gRPC APIs. Has embedded mode (in-process, no server needed) via `qdrant-client` | HIGH |
| qdrant-client (Python) | ~1.9+ | Python SDK | Direct integration, supports both remote and local/embedded mode | HIGH |

**Why Qdrant over alternatives:**

| Alternative | Why Not |
|-------------|---------|
| ChromaDB | Simpler but weaker filtering, less battle-tested at scale, SQLite-backed has known perf issues >100K vectors |
| Milvus | Heavy (requires etcd, MinIO, Pulsar). Overkill for 10K-100K files |
| Weaviate | Java/Go, heavier runtime. Good but Qdrant is leaner |
| pgvector | Requires PostgreSQL. Decent but ANN performance inferior to purpose-built vector DBs. No native hybrid search |
| FAISS | Library, not database. No persistence, filtering, or API out of the box. Good for prototyping only |
| LanceDB | Interesting (embedded, columnar) but younger ecosystem, fewer production deployments |

**Key Qdrant features for this project:**
- Payload filtering: filter by `file_type`, `directory`, `date_modified` before vector search
- Scroll API: iterate all vectors for maintenance/cleanup
- Snapshot/backup: portable across deployments
- Embedded mode: run in-process for development, switch to server for production
- Quantization: scalar/binary quantization to reduce memory on Jetson

---

### OCR & Document Parsing

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| Surya | ~0.6+ | Primary OCR engine | ML-based, significantly better accuracy than Tesseract on varied layouts. Supports 90+ languages. Line-level detection + recognition. Runs on GPU | MEDIUM |
| Tesseract (pytesseract) | 5.x | Fallback OCR | Mature, CPU-only option for Jetson/VPS. Worse on complex layouts but reliable for clean text | HIGH |
| PyMuPDF (fitz) | ~1.24+ | PDF text extraction and rendering | Fast native PDF text extraction (no OCR needed for text PDFs). Renders pages to images for OCR pipeline. Replaces both pdfminer and pdf2image | HIGH |
| python-docx | ~1.1+ | DOCX text extraction | Standard library for Word documents | HIGH |
| openpyxl | ~3.1+ | XLSX text extraction | Standard library for Excel spreadsheets | HIGH |
| python-pptx | ~0.6+ | PPTX text extraction | Standard library for PowerPoint | HIGH |
| Pandoc (via pypandoc) | ~1.13+ | Fallback for other doc formats | Handles ODT, RTF, EPUB, etc. | MEDIUM |
| Pillow | ~10.0+ | Image loading and preprocessing | Required by OCR and face recognition pipelines | HIGH |

**OCR Strategy:**
1. For PDFs: Try PyMuPDF text extraction first (fast, no GPU). If extracted text is too short relative to page count, fall back to OCR.
2. For images: Always run OCR (Surya on GPU, Tesseract on CPU-only deployments).
3. Store OCR confidence scores in metadata for quality filtering.

**Not:** EasyOCR (slower than Surya, lower accuracy on English). PaddleOCR (excellent but complex dependency chain, PaddlePaddle framework conflict with PyTorch). docTR (good but Surya has overtaken it).

---

### Face Recognition

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| InsightFace | ~0.7+ | Face detection + embedding | State-of-the-art face recognition. ArcFace embeddings. Detects multiple faces per image. ONNX-based inference (no heavy framework dependency) | HIGH |
| ONNX Runtime | ~1.17+ | InsightFace inference backend | InsightFace uses ONNX models internally. Shared dependency with embedding optimization | HIGH |
| scikit-learn | ~1.4+ | Face embedding clustering/matching | KNN for face lookup, cosine similarity for matching. No need for a separate vector DB collection -- face embeddings are few enough for brute-force | HIGH |

**Face Recognition Pipeline:**
1. InsightFace detects faces and produces 512-dim ArcFace embeddings
2. Store face embeddings in a simple SQLite table (face_id, person_name, embedding_blob, source_image_path)
3. For search: embed uploaded face, cosine similarity against known faces, return matching images
4. Separate from text vector DB -- face embeddings are a different space and much smaller dataset

**Not:** dlib (slower, less accurate than InsightFace). DeepFace (wrapper library, adds unnecessary abstraction). face_recognition (dlib wrapper, same issues).

---

### Local LLM Serving

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| Ollama | ~0.3+ | Primary LLM serving | Simple model management (pull/run), OpenAI-compatible API, GPU auto-detection, runs on all platforms. One command to serve any GGUF model. Supports multimodal models (LLaVA, Llama 3.2 Vision) | HIGH |
| Model: `llama3.1:8b-instruct-q4_K_M` | — | Primary text LLM | Good balance of quality/speed on 12GB VRAM. 4-bit quantized fits with room for embedding model | HIGH |
| Model: `llava:13b-v1.6-q4_K_M` | — | Multimodal (vision) LLM | Image understanding for visual reasoning about retrieved images. Or use `llama3.2-vision:11b` if available | MEDIUM |

**Why Ollama over alternatives:**

| Alternative | Why Not |
|-------------|---------|
| vLLM | Better throughput for multi-user serving but heavier setup, worse for single-user. No built-in model management. Requires more VRAM (no CPU offload) |
| llama.cpp server | Lower-level, manual model management. Ollama wraps this with better UX |
| LocalAI | Tries to do everything; less polished than Ollama for LLM serving specifically |
| text-generation-webui | UI-focused, not API-first. Overkill for serving |

**LLM Integration Strategy:**
- Use Ollama's OpenAI-compatible API (`/v1/chat/completions`) so the backend code is model-agnostic
- Streaming responses via SSE for responsive UI
- For Jetson Xavier: use smaller models (`phi-3-mini:3.8b-q4_K_M` or `gemma2:2b`)
- Keep the API interface identical regardless of backend -- future swap to vLLM for multi-user is just a URL change

---

### Reranking

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| sentence-transformers CrossEncoder | ~3.0+ | Rerank retrieved chunks | Cross-encoder models (e.g., `cross-encoder/ms-marco-MiniLM-L-6-v2`) dramatically improve retrieval precision. Run after initial vector search top-K | HIGH |
| Model: `cross-encoder/ms-marco-MiniLM-L-6-v2` | — | Reranking model | Fast (22MB), accurate. Score each query-chunk pair and reorder | HIGH |

**Not:** Cohere Rerank (cloud), custom reranking (unnecessary when cross-encoders work well), no reranking at all (significant quality loss -- bi-encoder retrieval alone misses nuance).

---

### Web UI (Frontend)

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| SvelteKit | ~2.0+ | Frontend framework | Lighter than React, excellent DX, built-in SSR/routing, smaller bundle. For a search UI with filters, Svelte's reactivity model is cleaner than React's | MEDIUM |
| TailwindCSS | ~3.4+ | Styling | Utility-first, fast iteration, no CSS bloat | HIGH |

**Alternative: React + Vite** -- if the team already knows React, use it. The frontend is not complex enough for framework choice to matter much. Pick what you know.

**Not:** Next.js (overkill SSR for a local tool), Angular (overkill), plain HTML/JS (maintainability suffers as search UI grows with filters, facets, image thumbnails).

**Frontend requirements driving choice:**
- Search bar with filter dropdowns (folder, file type, date range)
- Streaming LLM response display
- Image thumbnail grid in results
- Face upload/search widget
- Source file path links

---

### Database (Metadata & State)

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| SQLite | 3.x | File metadata, indexing state, face tags, user auth | Zero-config, single-file, portable. Perfect for metadata (file paths, chunk mappings, last-indexed timestamps, face names). No need for PostgreSQL when there's one server | HIGH |
| aiosqlite | ~0.20+ | Async SQLite for FastAPI | Non-blocking DB access in async FastAPI handlers | HIGH |

**SQLite tables needed:**
- `files`: path, hash, size, modified_date, last_indexed, file_type
- `chunks`: chunk_id, file_id, chunk_index, qdrant_point_id
- `faces`: face_id, person_name, embedding_blob, source_image_path
- `face_occurrences`: face_id, image_path, bbox_x, bbox_y, bbox_w, bbox_h
- `users`: user_id, username, password_hash

**Not:** PostgreSQL (unnecessary operational overhead for single-server), MongoDB (schema-less is wrong choice for structured metadata), Redis (useful later for caching but not primary store).

---

### Text Chunking

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| LangChain text_splitters | ~0.1+ | Text chunking | Use ONLY the `RecursiveCharacterTextSplitter` from `langchain-text-splitters`. This is the one LangChain component worth using -- well-tested, handles code and prose. Do NOT import anything else from LangChain | MEDIUM |
| Alternative: custom chunker | — | If avoiding LangChain entirely | Simple recursive split on `\n\n`, `\n`, `. `, ` ` with overlap. ~50 lines of code | HIGH |

**Chunking strategy:**
- Chunk size: 512 tokens (matches embedding model context window)
- Overlap: 50 tokens (preserves context across boundaries)
- Metadata per chunk: file_path, chunk_index, file_type, page_number (for PDFs)
- Code files: split on function/class boundaries where possible

**Not:** LlamaIndex node parsers (heavy dependency for simple splitting), unstructured.io (cloud-first, heavy). Full LangChain (massive dependency tree for minimal value in a custom RAG system).

---

### Task Scheduling (Indexing)

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| APScheduler | ~3.10+ | Scheduled indexing jobs | Lightweight, in-process scheduler. Cron-like scheduling without external dependencies. Trigger re-indexing on interval or cron expression | HIGH |

**Not:** Celery (requires Redis/RabbitMQ broker -- overkill), cron (OS-level, not portable across Windows/Linux), Airflow (way overkill).

**Scheduling strategy:**
- Full scan: nightly (compare file hashes, re-index changed files)
- Quick scan: every 2 hours (check file modification times only)
- Manual trigger: API endpoint to force re-index specific paths

---

### Authentication

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| passlib + bcrypt | ~1.7 / ~4.1 | Password hashing | Industry standard, bcrypt is correct choice for password storage | HIGH |
| python-jose | ~3.3 | JWT tokens | Stateless auth tokens for API calls | HIGH |

**Auth strategy:** Simple JWT-based auth. Login endpoint returns token, frontend stores in localStorage, sent as Bearer token. No OAuth/OIDC needed for small trusted team.

---

### Containerization & Deployment

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| Docker + Docker Compose | ~24+ / ~2.24+ | Container orchestration | Standard. Compose defines all services (API, Qdrant, Ollama, frontend). Volumes for persistent data | HIGH |
| NVIDIA Container Toolkit | ~1.14+ | GPU passthrough in Docker | Required for GPU access in containers on both RTX 4070 Ti and Jetson Xavier | HIGH |

**Docker Compose services:**
1. `api` -- FastAPI backend (custom image)
2. `qdrant` -- Vector DB (official image)
3. `ollama` -- LLM serving (official image)
4. `frontend` -- SvelteKit/Nginx (custom image)

**Not:** Kubernetes (overkill for single-machine deployment), Podman (Docker is more widely documented for GPU workloads).

---

### Web Search Fallback

| Technology | Version | Purpose | Why | Confidence |
|------------|---------|---------|-----|------------|
| SearXNG | ~2024+ | Self-hosted meta search | Privacy-respecting, self-hosted, aggregates multiple search engines. No API key needed. Docker image available | MEDIUM |
| Alternative: DuckDuckGo API | — | Simpler fallback | `duckduckgo-search` Python package. No self-hosting needed but rate-limited | MEDIUM |

**Fallback strategy:**
1. Run RAG retrieval
2. Score relevance of top chunks (cross-encoder score threshold)
3. If below threshold, query SearXNG/DDG
4. Present web results alongside local results with clear labeling

---

## Full Stack Visualization

```
User Browser
    |
    v
[SvelteKit Frontend] -- Static served via Nginx/Docker
    |
    v (REST + SSE)
[FastAPI Backend]
    |--- [Qdrant] (vector search)
    |--- [SQLite] (metadata, auth, faces)
    |--- [Ollama] (LLM inference)
    |--- [SearXNG] (web fallback)
    |
    v (background)
[APScheduler Indexing Pipeline]
    |--- File crawler
    |--- PyMuPDF / python-docx / openpyxl (text extraction)
    |--- Surya / Tesseract (OCR)
    |--- InsightFace (face detection/embedding)
    |--- sentence-transformers (text embedding)
    |--- Qdrant (vector upsert)
    |--- SQLite (metadata upsert)
```

---

## Alternatives Considered (Summary)

| Category | Recommended | Alternative | Why Not |
|----------|-------------|-------------|---------|
| API Framework | FastAPI | Flask, Django | No async, overkill respectively |
| Vector DB | Qdrant | ChromaDB, Milvus, pgvector | Perf at scale, too heavy, inferior ANN |
| Embedding | sentence-transformers | LangChain embeddings | Unnecessary wrapper abstraction |
| OCR | Surya + Tesseract | EasyOCR, PaddleOCR | Slower, dependency conflicts |
| Face Recognition | InsightFace | dlib, DeepFace | Slower/less accurate, unnecessary wrapper |
| LLM Serving | Ollama | vLLM, llama.cpp, LocalAI | Heavier setup, lower-level, less polished |
| Frontend | SvelteKit | React, Next.js, Angular | Lighter (but React acceptable if team knows it) |
| Metadata DB | SQLite | PostgreSQL, MongoDB | Unnecessary overhead, wrong model |
| Scheduler | APScheduler | Celery, cron | Overkill, not portable |
| Orchestration | LangChain | LlamaIndex, Haystack | Avoid orchestration frameworks entirely -- custom pipeline is clearer and more debuggable for this use case |

---

## Installation (Approximate)

```bash
# Core API
pip install fastapi uvicorn[standard] aiosqlite python-multipart

# ML / Embedding
pip install sentence-transformers onnxruntime-gpu torch torchvision

# Vector DB
pip install qdrant-client

# Document parsing
pip install PyMuPDF python-docx openpyxl python-pptx pypandoc pillow

# OCR
pip install surya-ocr pytesseract

# Face recognition
pip install insightface

# Reranking
# (included in sentence-transformers)

# LLM client
pip install openai  # Use OpenAI client to talk to Ollama's compatible API

# Scheduling
pip install apscheduler

# Auth
pip install passlib[bcrypt] python-jose[cryptography]

# Text splitting
pip install langchain-text-splitters
# OR implement custom 50-line splitter

# Web search fallback
pip install duckduckgo-search

# Dev
pip install pytest httpx ruff mypy
```

```bash
# Frontend
npm create svelte@latest frontend
cd frontend && npm install -D tailwindcss
```

---

## Hardware-Specific Configurations

### RTX 4070 Ti (12GB VRAM) -- Primary

- Embedding model: `nomic-embed-text-v1.5` (768-dim)
- LLM: `llama3.1:8b-instruct-q4_K_M` (~5GB VRAM)
- Vision LLM: `llava:13b-v1.6-q4_K_M` (~8GB VRAM, swap with text LLM)
- OCR: Surya (GPU)
- Face: InsightFace with CUDA
- Reranker: cross-encoder on GPU

### Jetson Xavier (constrained)

- Embedding model: `all-MiniLM-L6-v2` (384-dim, ONNX)
- LLM: `phi-3-mini:3.8b-q4_K_M` or `gemma2:2b`
- OCR: Tesseract (CPU) -- Surya may not fit alongside LLM
- Face: InsightFace with CUDA (Jetson has small GPU)
- Reranker: cross-encoder on CPU (small model)

### VPS (no GPU)

- Embedding model: `all-MiniLM-L6-v2` (ONNX, CPU)
- LLM: External API or very small quantized model
- OCR: Tesseract only
- Face: InsightFace CPU mode (slower)

---

## Version Verification Status

| Package | Version Listed | Verified? | Notes |
|---------|---------------|-----------|-------|
| FastAPI | ~0.110+ | NO -- verify on PyPI | Training data, likely current |
| sentence-transformers | ~3.0+ | NO -- verify on PyPI | Major v3 release was late 2024 |
| Qdrant | ~1.9+ | NO -- verify on PyPI/GitHub | Was ~1.7-1.8 in training data |
| Surya | ~0.6+ | NO -- verify on PyPI | Actively developed, versions may have jumped |
| InsightFace | ~0.7+ | NO -- verify on PyPI | Stable, infrequent releases |
| Ollama | ~0.3+ | NO -- verify on GitHub | Rapid release cadence |
| All others | As listed | NO | Verify all before `pip install` |

**Action required:** Before implementation, run `pip install --dry-run` to check latest compatible versions. Pin exact versions in `requirements.txt` after verification.

---

## Sources

- Training data (Anthropic, through early 2025) -- PRIMARY source for all recommendations
- Unable to verify against live PyPI, Context7, or official docs due to tool restrictions
- Confidence levels downgraded accordingly; core architectural recommendations (Qdrant, FastAPI, Ollama, InsightFace) are well-established enough to be HIGH confidence despite lack of live verification
