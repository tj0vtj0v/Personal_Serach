# Architecture Patterns

**Domain:** Self-hosted RAG personal search system
**Researched:** 2026-03-06
**Confidence:** MEDIUM (based on established RAG patterns; no live verification of latest library versions)

## Recommended Architecture

PersonalSearch is best structured as a **pipeline-oriented microservice architecture** with two distinct workflows sharing common infrastructure. This is the dominant pattern in self-hosted RAG systems because the indexing workload (batch, GPU-heavy, scheduled) has fundamentally different runtime characteristics from the query workload (interactive, latency-sensitive, on-demand).

### High-Level System Diagram

```
                         +------------------+
                         |   Web Search UI  |
                         |   (SvelteKit /   |
                         |    Next.js)      |
                         +--------+---------+
                                  |
                         +--------+---------+
                         |    API Gateway   |
                         |  (FastAPI/Litestar)|
                         +--------+---------+
                                  |
              +-------------------+-------------------+
              |                                       |
    +---------+---------+               +-------------+-------------+
    |  Query Pipeline   |               |   Indexing Pipeline       |
    |                   |               |   (Scheduled Worker)      |
    | 1. Query Embed    |               |                           |
    | 2. Vector Search  |               | 1. File Discovery         |
    | 3. Rerank         |               | 2. Filter/Dedup           |
    | 4. Relevance Gate |               | 3. Extract (OCR/Parse)    |
    | 5. Web Fallback   |               | 4. Chunk                  |
    | 6. LLM Generate   |               | 5. Embed                  |
    +---+-------+---+---+               | 6. Face Detection         |
        |       |   |                   | 7. Store                  |
        |       |   |                   +---+-------+---+-----------+
        |       |   |                       |       |   |
   +----+--+ +--+---+--+ +---------+  +----+--+ +--+---+--+
   |Vector | |  LLM    | |  Web    |  |Vector | | File    |
   |  DB   | | Server  | | Search  |  |  DB   | | System  |
   +-------+ +---------+ +---------+  +-------+ +---------+
   (Qdrant)  (Ollama/     (SearXNG/   (shared)   (mounted
              vLLM)        Tavily)                 drives)
```

### Component Boundaries

| Component | Responsibility | Communicates With | Protocol |
|-----------|---------------|-------------------|----------|
| **Web UI** | Search interface, filters, result display, face upload | API Gateway | HTTP/REST |
| **API Gateway** | Auth, request routing, rate limiting, session management | Query Pipeline, Indexing Pipeline (trigger) | Internal function calls or message queue |
| **Query Pipeline** | Embed query, retrieve, rerank, relevance check, generate | Vector DB, LLM Server, Web Fallback, File System (for full content) | gRPC or HTTP to services |
| **Indexing Pipeline** | Crawl, extract, chunk, embed, store | File System, Vector DB, Face DB, Metadata DB | Direct DB writes |
| **Vector DB** | Store and search embeddings | Query Pipeline, Indexing Pipeline | Native client protocol |
| **LLM Server** | Text generation, multimodal reasoning | Query Pipeline | HTTP (OpenAI-compatible API) |
| **Metadata DB** | File paths, modification times, chunk mappings, face tags, indexing state | Both pipelines | SQL |
| **Web Fallback** | External search when local retrieval insufficient | Query Pipeline | HTTP |
| **Face Recognition Service** | Detect faces, compute face embeddings, match faces | Indexing Pipeline, Query Pipeline | Internal API |

### Critical Boundary Decision: Monorepo with Service Separation

Use a **single repository with internal service boundaries**, not separate repos. The system is small enough that a monorepo avoids coordination overhead, but services should be independently deployable containers. Structure:

```
personalsearch/
  services/
    api/              # FastAPI gateway + query pipeline
    indexer/          # Scheduled indexing worker
    ui/               # Web frontend
  shared/
    models/           # Pydantic models, shared types
    embedding/        # Embedding model wrapper (swappable)
    llm/              # LLM client wrapper (swappable)
    extraction/       # File parsing, OCR, chunking
    face/             # Face detection/recognition
  config/             # Configuration files per deployment target
  docker/             # Dockerfiles, compose files
  tests/
```

## Data Flow

### Indexing Flow (Batch, Scheduled)

```
1. Scheduler triggers crawl
   |
2. File Discovery: Walk configured paths, apply exclusion filters
   |  (skip .git, __pycache__, node_modules, IDE files, etc.)
   |
3. Change Detection: Compare file path + mtime + size against metadata DB
   |  New/modified -> process. Deleted -> remove embeddings + metadata.
   |
4. Content Extraction (per file type):
   |  - Text/Code/Markdown: direct read
   |  - PDF: pdfplumber/PyMuPDF for text, OCR fallback for scanned pages
   |  - Images: OCR via Tesseract/EasyOCR + generate image description via multimodal model
   |  - Office docs: python-docx, openpyxl, python-pptx
   |  - Spreadsheets: extract cell content with sheet/column context
   |
5. Chunking: Split extracted text into overlapping chunks
   |  Strategy: recursive character splitting, 512-1024 tokens, 100-token overlap
   |  Preserve metadata: file path, page number, sheet name, chunk position
   |
6. Embedding: Batch embed chunks via local model
   |  Model loaded once, process all chunks in batches of 32-64
   |
7. Face Processing (images only):
   |  Detect faces -> compute face embedding -> store in face index
   |  Match against known faces -> tag with person name
   |
8. Storage:
   |  - Vector DB: chunk embedding + chunk ID
   |  - Metadata DB: chunk ID -> file path, position, file type, mtime, face tags
   |  - Thumbnail cache: resized images for search results
```

### Query Flow (Interactive, On-Demand)

```
1. User submits query (text, optional face photo, optional filters)
   |
2. Query Processing:
   |  - Text query -> embed with same model as indexing
   |  - Face photo -> compute face embedding
   |  - Filters -> translate to metadata constraints
   |
3. Retrieval:
   |  - Vector similarity search (top-K, K=20-50)
   |  - Apply metadata filters (folder, date range, file type)
   |  - Face similarity search if face photo provided
   |
4. Reranking:
   |  - Cross-encoder reranker scores query-chunk relevance
   |  - Reorder results, take top-N (N=5-10)
   |
5. Relevance Gate:       <--- CRITICAL DECISION POINT
   |  - Score top results against relevance threshold
   |  - If below threshold -> trigger web fallback
   |  - If above threshold -> proceed to generation
   |
6. Web Fallback (conditional):
   |  - Send query to web search API (SearXNG or Tavily)
   |  - Retrieve web results, include in context alongside any local results
   |
7. Full Content Retrieval:
   |  - For top-N chunks, read FULL file content from filesystem
   |  - Attach metadata: filename, path, file type, page/section info
   |
8. LLM Generation (dual perspective):
   |  - Prompt 1: "Answer from perspective A" with full file content + metadata
   |  - Prompt 2: "Answer from perspective B" with same context
   |  - Both include source paths in output
   |
9. Response Assembly:
   |  - Two perspective answers with source citations
   |  - Inline image thumbnails for image results
   |  - Source file paths as clickable links
```

### Data Storage Model

```
Metadata DB (SQLite/PostgreSQL):
  files:       id, path, filename, extension, size, mtime, last_indexed, drive_id
  chunks:      id, file_id, chunk_index, start_char, end_char, token_count
  faces:       id, file_id, person_name, bbox_x, bbox_y, bbox_w, bbox_h
  index_runs:  id, started_at, completed_at, files_processed, files_added, files_removed

Vector DB (Qdrant):
  collection "chunks":    vector(384-768d), payload: {chunk_id, file_id, file_path, file_type}
  collection "faces":     vector(512d), payload: {face_id, file_id, person_name}
```

## Patterns to Follow

### Pattern 1: Provider Abstraction for Swappable Components

**What:** Abstract embedding models, LLM backends, and source connectors behind interfaces so they can be swapped via configuration, not code changes.

**When:** Always. This is a core project requirement.

**Example:**
```python
# shared/embedding/base.py
from abc import ABC, abstractmethod

class EmbeddingProvider(ABC):
    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        ...

    @abstractmethod
    def embed_query(self, query: str) -> list[float]:
        ...

    @property
    @abstractmethod
    def dimension(self) -> int:
        ...

# shared/embedding/sentence_transformer.py
class SentenceTransformerProvider(EmbeddingProvider):
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model_name)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return self.model.encode(texts, normalize_embeddings=True).tolist()

    @property
    def dimension(self) -> int:
        return self.model.get_sentence_embedding_dimension()

# Configuration selects provider:
# config.yaml -> embedding.provider: "sentence_transformer"
#                embedding.model: "all-MiniLM-L6-v2"
```

**Why:** Jetson Xavier may need smaller/quantized models. Future upgrades to better embedding models should be config changes, not refactors.

### Pattern 2: Chunk-Reference Architecture (Not Content Storage)

**What:** Vector DB stores embeddings + chunk IDs + lightweight metadata. Full file content is read from the filesystem at query time, not stored in the database.

**When:** Always for this project (explicit requirement).

**Example:**
```python
# At indexing time: store reference, not content
vector_db.upsert(
    id=chunk_id,
    vector=embedding,
    payload={
        "file_path": "/mnt/drive1/docs/report.pdf",
        "file_type": "pdf",
        "page": 3,
        "chunk_index": 7,
    }
)

# At query time: retrieve reference, then read file
results = vector_db.search(query_embedding, limit=10)
for result in results:
    full_content = read_file(result.payload["file_path"])
    # Pass full_content to LLM
```

**Why:** Avoids data duplication, keeps DB lightweight, ensures LLM always sees current file content (not stale copies).

### Pattern 3: Relevance Gate Before Generation

**What:** After retrieval and reranking, score the top results against a threshold before sending to the LLM. If results are poor, trigger web fallback BEFORE generation -- not after.

**When:** Every query.

**Example:**
```python
reranked = reranker.rerank(query, retrieved_chunks, top_k=5)
max_relevance = max(r.score for r in reranked)

if max_relevance < RELEVANCE_THRESHOLD:
    web_results = web_search(query)
    context = merge_contexts(reranked, web_results)
    source = "mixed"
else:
    context = reranked
    source = "local"

answer = llm.generate(query, context, source_type=source)
```

**Why:** Generating answers from irrelevant chunks produces hallucinations. The relevance gate is the project's key architectural decision -- it prevents the most common RAG failure mode.

### Pattern 4: Hardware-Aware Configuration Profiles

**What:** Define deployment profiles that adjust model sizes, batch sizes, and concurrency based on target hardware.

**When:** Deploying to different hardware targets.

**Example:**
```yaml
# config/profiles/4070ti.yaml
embedding:
  model: "BAAI/bge-base-en-v1.5"
  batch_size: 64
  device: "cuda"
llm:
  model: "llama3.1:8b"
  context_length: 8192
indexer:
  workers: 4
  ocr_gpu: true

# config/profiles/xavier.yaml
embedding:
  model: "all-MiniLM-L6-v2"
  batch_size: 16
  device: "cuda"  # Jetson CUDA
llm:
  model: "phi3:mini"
  context_length: 4096
indexer:
  workers: 2
  ocr_gpu: false  # CPU OCR on Xavier to save VRAM
```

### Pattern 5: Idempotent Incremental Indexing

**What:** Each indexing run compares filesystem state against the metadata DB and only processes changes. Re-running the indexer on an unchanged filesystem is a no-op.

**When:** Every scheduled index run.

**Example:**
```python
def should_reindex(file_path: str, metadata_db) -> bool:
    record = metadata_db.get_file(file_path)
    if record is None:
        return True  # New file
    stat = os.stat(file_path)
    return (stat.st_mtime > record.mtime or
            stat.st_size != record.size)

def cleanup_deleted(metadata_db, configured_paths):
    indexed_files = metadata_db.get_all_file_paths()
    for path in indexed_files:
        if not os.path.exists(path):
            metadata_db.delete_file(path)
            vector_db.delete_by_file(path)
```

## Anti-Patterns to Avoid

### Anti-Pattern 1: Monolithic Pipeline

**What:** Single process that handles both indexing and serving, sharing GPU resources.

**Why bad:** Indexing is GPU-intensive and can starve query serving. A long indexing run blocks search. OOM risk when both compete for VRAM on 12GB card.

**Instead:** Separate indexing worker from API server. On the 4070 Ti, time-slice GPU access: index during off-hours or with reduced batch size when API server is active. Use a simple mutex or scheduling approach.

### Anti-Pattern 2: Storing Full Content in Vector DB

**What:** Embedding the chunk text directly in vector DB payloads.

**Why bad:** Bloats the vector DB, duplicates data, content goes stale if files change between index runs. With 10K-100K files, this adds significant storage.

**Instead:** Store file path + chunk position. Read file content at query time. This also means the LLM always gets the current version of the file.

### Anti-Pattern 3: One-Size-Fits-All Chunking

**What:** Using the same chunking strategy for code, documents, spreadsheets, and images.

**Why bad:** Code needs syntax-aware splitting (by function/class). Spreadsheets need row/column context preservation. PDFs need page-aware splitting. A flat character splitter destroys structure.

**Instead:** File-type-aware chunking strategies:
- **Code:** Split by function/class boundaries using tree-sitter or AST parsing
- **Documents:** Recursive character splitting respecting paragraph/section breaks
- **Spreadsheets:** Per-sheet, with column headers attached to each row group
- **Images:** Single "chunk" per image (OCR text + optional description)
- **Presentations:** Per-slide chunking with slide title as context

### Anti-Pattern 4: Tight Coupling to Specific Models

**What:** Hardcoding model names, dimension sizes, or prompt formats throughout the codebase.

**Why bad:** Embedding models and LLMs evolve fast. Switching from `all-MiniLM-L6-v2` (384d) to `bge-base-en-v1.5` (768d) should not require a codebase search-and-replace.

**Instead:** Provider abstraction (Pattern 1) with dimension and format metadata in the provider class.

### Anti-Pattern 5: Embedding Model Mismatch

**What:** Using different embedding models (or different versions) for indexing vs. querying.

**Why bad:** Embeddings from different models are incompatible. Search results will be meaningless. This is the single most common RAG deployment bug.

**Instead:** Store the embedding model identifier + version in metadata DB. On model change, flag that a full re-index is required. Validate model match at query time.

## Scalability Considerations

| Concern | At 10K files | At 100K files | At 1M files |
|---------|-------------|---------------|-------------|
| **Index time** | ~30min on 4070 Ti | ~5 hours | Need sharding, parallel workers |
| **Vector DB size** | ~100MB (in-memory OK) | ~1-5GB (still fits memory) | Need disk-backed index |
| **Query latency** | <500ms | <1s with HNSW | May need pre-filtering |
| **Storage (metadata)** | SQLite fine | SQLite fine | Consider PostgreSQL |
| **Re-indexing** | Full re-index acceptable | Incremental essential | Incremental + partitioned |
| **Face recognition** | Linear scan OK | Need ANN index | Need ANN index + clustering |

For the stated 10K-100K range, SQLite for metadata and Qdrant for vectors will handle the load without issue. The architecture does not need distributed systems at this scale.

## Deployment Architecture

### Container Structure

```
docker-compose.yml
  services:
    api:           # FastAPI + Query Pipeline
      gpu: true    # Needs GPU for query embedding + LLM
      ports: 8080

    indexer:        # Indexing Worker
      gpu: true     # Needs GPU for batch embedding + OCR
      volumes: [configured drives]
      restart: unless-stopped

    qdrant:         # Vector DB
      ports: 6333
      volumes: [qdrant-data]

    ollama:         # LLM Server (or vLLM)
      gpu: true
      ports: 11434
      volumes: [model-cache]

    ui:             # Web Frontend
      ports: 3000
```

### GPU Sharing Strategy (4070 Ti, 12GB VRAM)

The 4070 Ti must share GPU across embedding, LLM inference, and potentially OCR. Strategy:

1. **Ollama** manages LLM models with automatic VRAM allocation/eviction
2. **Embedding model** is small (~200-500MB VRAM), can coexist with Ollama
3. **During indexing:** Pause or throttle query serving, or run embedding on CPU
4. **OCR (EasyOCR/Tesseract):** CPU-based to avoid VRAM contention

On Jetson Xavier (limited memory), use smaller models and CPU fallbacks more aggressively.

## Suggested Build Order (Dependencies)

The following order reflects hard dependencies between components:

```
Phase 1: Foundation
  [Metadata DB Schema] ----+
  [Config System]     ----+----> Required by everything
  [Provider Abstractions] -+

Phase 2: Indexing Pipeline (can work standalone, no UI needed)
  [File Discovery + Filtering]
  [Content Extraction (text, PDF, Office)]
  [Chunking Strategies]
  [Embedding Provider (sentence-transformers)]
  [Vector DB Integration (Qdrant)]
  [Incremental Change Detection]

  Dependency: Phase 1 complete

Phase 3: Query Pipeline (needs Phase 2 data to search)
  [Query Embedding]
  [Vector Search + Metadata Filtering]
  [Reranking (cross-encoder)]
  [Relevance Gate]
  [Full Content Retrieval from Filesystem]
  [LLM Generation (single perspective first)]

  Dependency: Phase 2 complete (need indexed data)

Phase 4: Web Interface
  [Search UI (query input, filters)]
  [Results Display (with source paths)]
  [Image Thumbnails]
  [Authentication]

  Dependency: Phase 3 API exists

Phase 5: Advanced Features
  [Dual Perspective Generation]
  [Web Fallback Integration]
  [OCR for Images]
  [Face Recognition Pipeline]
  [Face Search in UI]
  [Multimodal LLM for Image Reasoning]

  Dependency: Phases 3-4 working end-to-end

Phase 6: Deployment + Hardening
  [Dockerization]
  [Hardware Profiles (4070 Ti, Xavier, VPS)]
  [Scheduling (cron/systemd for indexer)]
  [Monitoring + Logging]

  Dependency: Can start containers in Phase 2, finalize here
```

**Build order rationale:**
- The indexing pipeline must exist before the query pipeline (nothing to search without data)
- The query pipeline must exist before the UI (nothing to display without results)
- Face recognition and multimodal are additive features that can be deferred -- they don't change the core data flow, they add parallel retrieval paths
- Containerization should be started early (develop inside containers from Phase 2) but finalized last

## Technology Choices (Architecture-Relevant)

| Layer | Recommendation | Why |
|-------|---------------|-----|
| **API Framework** | FastAPI (Python) | Native async, automatic OpenAPI docs, strong typing with Pydantic, dominant in ML/AI tooling |
| **Vector DB** | Qdrant | Self-hosted, good filtering support, gRPC + REST, handles 100K+ vectors easily, active development |
| **Metadata DB** | SQLite (start) -> PostgreSQL (if needed) | Zero-config, sufficient for 100K files, upgrade path clear |
| **LLM Serving** | Ollama | Simple API, model management, GPU memory management, OpenAI-compatible endpoint |
| **Embedding** | sentence-transformers (Python lib) | Direct GPU access, many model options, works on both CUDA and Jetson |
| **Reranking** | cross-encoder via sentence-transformers | Same library, proven reranking quality |
| **OCR** | Tesseract (via pytesseract) | Mature, CPU-based, no VRAM needed |
| **Face Recognition** | InsightFace | State-of-the-art accuracy, GPU-accelerated, produces embeddings storable in Qdrant |
| **Web UI** | SvelteKit or plain Svelte + Vite | Lightweight, fast, no heavy framework overhead for a search UI |
| **Containerization** | Docker Compose | Sufficient for single-node deployment, NVIDIA Container Toolkit for GPU |

## Sources

- Architecture patterns are based on established RAG system design principles (LangChain, LlamaIndex, Haystack reference architectures)
- Qdrant, Ollama, sentence-transformers, InsightFace, FastAPI are well-established projects with extensive documentation
- Hardware constraints (4070 Ti 12GB, Jetson Xavier) informed GPU sharing strategy
- Confidence is MEDIUM because no live verification of latest library versions was performed; the architectural patterns themselves are HIGH confidence as they are well-established
