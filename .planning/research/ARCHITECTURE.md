# Architecture Patterns

**Domain:** Self-hosted RAG personal search system — v2.0 integration architecture
**Researched:** 2026-03-11
**Confidence:** HIGH (based on direct inspection of v1.0 codebase + verified library documentation)

---

## Context: What v1.0 Shipped

The existing codebase is a clean foundation. Understanding exactly what exists prevents accidental duplication or contradiction:

**Existing modules (do not recreate):**
- `backend/app/db/models.py` — SQLAlchemy 2.0 ORM: `File`, `Chunk`, `IndexRun` tables
- `backend/app/providers/base.py` — `@runtime_checkable` Protocols: `EmbeddingProvider`, `LLMProvider`, `VectorDBProvider`
- `backend/app/providers/factory.py` — env-var-driven factory for all three providers
- `backend/app/providers/embedding/sentence_transformers.py` — concrete embedding impl
- `backend/app/providers/llm/ollama.py` — Ollama LLM impl (uses `generate(prompt: str) -> str`)
- `backend/app/providers/vector_db/qdrant.py` — Qdrant impl (`upsert`, `search`, `ensure_collection`)
- `backend/app/crawl/scanner.py` — `FileScanner` + `compute_hash` (SHA-256 streaming)
- `backend/app/crawl/service.py` — `CrawlService.crawl()`: discovers files, diffs against DB, upserts/deletes `File` rows. No extraction.
- `backend/app/auth/password.py` — `pwdlib.PasswordHash.recommended()` (already hashes passwords — Argon2id or bcrypt depending on pwdlib defaults)
- `backend/app/main.py` — FastAPI app with hardware detection at startup, JWT auth, three routers: `/api/health`, `/api/crawl`, `/api/auth`
- `frontend/src/` — SvelteKit 5 UI shell: `SearchBar`, `ResultsList`, `AnswerPanel`, `FilterPanel`, `ResultCard`, `DualAnswerLayout` — all wired to stub data
- Alembic migration `0001_initial_schema.py` — creates `files`, `chunks`, `index_runs`

**Key v1.0 constraints to preserve:**
- `CrawlService` receives a `Session` directly (sync SQLAlchemy) — no async DB yet
- `VectorDBProvider.search()` returns `list[dict]` — payload is arbitrary, no typed result model yet
- `LLMProvider.generate(prompt: str) -> str` — no streaming interface yet
- Auth: single user, `pwdlib` hashing already in place (good foundation for multi-user)
- Docker Compose overlays exist for three targets: `compose.windows.yml`, `compose.jetson.yml`, `compose.vps.yml`

---

## Recommended Architecture for v2.0

### High-Level System Diagram

```
+-----------------------------+
|      SvelteKit Frontend     |
|  SearchBar / ResultsList    |
|  FilterPanel / AnswerPanel  |
|  DirectoryManager (NEW)     |
|  FaceSearch (NEW)           |
+-------------+---------------+
              | HTTP/SSE
+-------------v---------------+
|        FastAPI Backend      |
|  /api/auth    (existing)    |
|  /api/crawl   (existing)    |
|  /api/search  (NEW)         |
|  /api/index   (NEW)         |
|  /api/sources (NEW)         |
|  /api/faces   (NEW)         |
|  /api/users   (NEW)         |
|  /api/open    (NEW)         |
+--+-------+-------+----------+
   |       |       |
   |  +----v---+  +v---------+
   |  | Qdrant |  |  SQLite  |
   |  | (dense)|  |  (meta)  |
   |  | (sparse|  +----------+
   |  |  NEW)  |
   |  +--------+
   |
+--v---------------------------+
|  IndexerService (NEW)        |
|  Runs in-process via         |
|  APScheduler background task |
|  or POST /api/index/run      |
|                              |
|  SourceConnector (abstract)  |
|   LocalSourceConnector       |  <-- wraps existing FileScanner
|   SSHSourceConnector (NEW)   |  <-- asyncssh
|                              |
|  ExtractionPipeline (NEW)    |
|   TextExtractor              |
|   OCRExtractor               |
|   ImageEmbedder (CLIP)       |
|   VideoFrameExtractor        |
|   FaceDetector               |
|                              |
|  ChunkingEngine (NEW)        |
|  EmbeddingProvider (exists)  |
|  VectorDBProvider (exists)   |
+------------------------------+
        |                |
+-------v------+  +-------v-----+
|   Ollama     |  | File System |
| (LLM + CLIP  |  | (local or   |
|  optionally) |  |  SSH remote)|
+--------------+  +-------------+
```

### Component Boundaries

| Component | Status | Responsibility | Communicates With |
|-----------|--------|---------------|-------------------|
| `app/routers/search.py` | NEW | Accept query, invoke QueryService, stream SSE response | QueryService, auth |
| `app/routers/index.py` | NEW | Trigger indexing, return run status, stream progress | IndexerService |
| `app/routers/sources.py` | NEW | CRUD for source paths (local + SSH), persist to SQLite | DB |
| `app/routers/faces.py` | NEW | Upload face photo, search by face, tag person names | FaceService |
| `app/routers/users.py` | NEW | Admin CRUD for users and groups | DB |
| `app/routers/open.py` | NEW | Return `file://` or `explorer /select,` URL for a file path | OS layer |
| `app/index/service.py` | NEW | Orchestrates full indexing pipeline for one file | All extractors, ChunkingEngine, providers |
| `app/index/pipeline.py` | NEW | Loops over SourceConnector results, calls IndexerService per file | SourceConnector, IndexerService |
| `app/index/scheduler.py` | NEW | APScheduler setup, wraps pipeline.run() on cron | Pipeline |
| `app/sources/local.py` | NEW (wraps existing) | Delegates to existing `FileScanner` | FileScanner |
| `app/sources/ssh.py` | NEW | asyncssh SFTP: list remote files, stream bytes locally | asyncssh |
| `app/extraction/text.py` | NEW | PDF (PyMuPDF), DOCX, XLSX, PPTX, plain text | PyMuPDF, python-docx, openpyxl, python-pptx |
| `app/extraction/ocr.py` | NEW | Surya (GPU) + pytesseract fallback | Surya, pytesseract |
| `app/extraction/clip.py` | NEW | open_clip image embeddings | open_clip |
| `app/extraction/video.py` | NEW | Frame extraction from video files | opencv-python |
| `app/extraction/face.py` | NEW | InsightFace detection + ArcFace embedding | insightface, onnxruntime |
| `app/query/service.py` | NEW | Orchestrates hybrid search, reranking, relevance gate, LLM gen | VectorDBProvider, reranker, LLMProvider |
| `app/query/reranker.py` | NEW | Cross-encoder reranking wrapper | sentence-transformers CrossEncoder |
| `app/query/bm25.py` | NEW | Sparse vector generation via Qdrant FastEmbed BM25 | fastembed |
| `app/auth/` | MODIFY | Add multi-user: users table, groups table, user FK on sources | DB |
| `app/db/models.py` | MODIFY | Add new tables (see schema section) | — |
| `app/providers/base.py` | MODIFY | Add `ClipProvider` Protocol + streaming variant for LLM | — |
| `app/providers/llm/ollama.py` | MODIFY | Add `stream_generate()` for SSE | Ollama |
| SvelteKit frontend | MODIFY | Replace all stub data with real API calls, add new pages | backend API |

---

## Data Flow

### Indexing Pipeline (Batch / Triggered)

```
POST /api/index/run  OR  APScheduler cron
              |
              v
   IndexPipeline.run(source_id)
              |
   SourceConnector.list_files()
    |-- LocalSourceConnector: delegates to FileScanner (existing)
    |-- SSHSourceConnector: asyncssh SFTP ls + stat
              |
              v
   For each file: CrawlService-style mtime+hash diff
   (reuse existing logic from app/crawl/service.py)
              |
    [NEW / MODIFIED files only]
              |
              v
   ExtractionRouter (dispatch by file extension)
    |
    +-- .pdf:
    |     PyMuPDF text extraction
    |     if text_density < threshold:
    |       OCRExtractor.run(pages)  <-- Surya GPU or Tesseract fallback
    |     ExtractedImages -> ClipEmbedder + FaceDetector
    |
    +-- .docx / .odt:
    |     python-docx -> text + embedded images
    |     Embedded images -> ClipEmbedder + FaceDetector
    |
    +-- .xlsx / .xls / .ods:
    |     openpyxl -> text with sheet/column headers prepended
    |
    +-- .pptx:
    |     python-pptx -> per-slide text (title + body)
    |     Slide images -> ClipEmbedder
    |
    +-- .txt / .md / .rst / code:
    |     direct read()
    |
    +-- .jpg / .png / .gif / .webp / .bmp:
    |     OCRExtractor for text in image
    |     ClipEmbedder for semantic image embedding
    |     FaceDetector for face detection
    |
    +-- .mp4 / .mkv / .avi / .mov:
    |     VideoFrameExtractor: min(3, 1 frame/60s) keyframes
    |     Each frame -> ClipEmbedder + FaceDetector
    |
    +-- unknown / unsupported:
          Skip, log to index_runs.stats
              |
              v
   ChunkingEngine (file-type-aware)
    |-- text/code: RecursiveCharacterTextSplitter (512 tok, 50 overlap)
    |-- PDF: page-aware split (preserve page number metadata)
    |-- XLSX: row-group chunks with column headers
    |-- PPTX: per-slide chunk
    |-- image: single chunk (OCR text)
    |-- video frame: single chunk per frame
              |
              v
   Embedding (text chunks via existing EmbeddingProvider)
   CLIP embedding (image/video frames via ClipProvider — new protocol)
              |
              v
   VectorDBProvider.upsert() to Qdrant:
    |-- collection "text_chunks": dense (nomic/MiniLM) + sparse (BM25 via FastEmbed)
    |-- collection "image_clips": dense CLIP vector
    |-- collection "faces": ArcFace 512-dim vector
              |
              v
   SQLite writes:
    |-- files: upsert (path, hash, mtime, size, file_type, source_id, owner_id)
    |-- chunks: insert per chunk (file_id, vector_id, chunk_index, chunk_type, page_num, metadata_json)
    |-- faces: insert per detected face (file_id, vector_id, person_name, bbox_json)
    |-- index_runs: update stats
```

### Query Pipeline (Interactive, Real-Time)

```
POST /api/search  {query, filters, face_image?}
              |
              v
   QueryService.search()
              |
   1. Query embedding (existing EmbeddingProvider)
      BM25 sparse vector generation (fastembed)
              |
   2. Hybrid retrieval from Qdrant "text_chunks":
      Qdrant Query API with prefetch:
        prefetch [dense vector search top-50]
        prefetch [sparse BM25 search top-50]
        fusion: RRF (Reciprocal Rank Fusion)
      + metadata filters: source_id IN user_visible_sources,
                          file_type, directory prefix, date range
              |
   3. If face_image provided:
      FaceDetector.embed(face_image) -> 512-dim vector
      Qdrant search "faces" collection -> matching file_ids
      Merge face matches with text retrieval results
              |
   4. If image/visual query detected:
      ClipProvider.embed_text(query) -> CLIP vector
      Qdrant search "image_clips" -> image results
      Merge with text results
              |
   5. Cross-encoder reranking (top-20 -> top-5):
      CrossEncoder.predict([(query, chunk_text), ...])
      Sort by score, take top-5
              |
   6. Relevance gate:
      max(reranked_scores) >= RELEVANCE_THRESHOLD?
      YES -> proceed to generation
      NO  -> trigger web fallback (SearXNG or duckduckgo-search)
             merge web results into context, label as "web"
              |
   7. Full content retrieval:
      For top-5 chunks: read file from SourceConnector
      Apply LLM context strategy:
        file_tokens <= context_window: pass full file
        else: ±5 pages around chunk + first/last 5 pages
              |
   8. LLM generation (dual perspective, streaming):
      Two Ollama /v1/chat/completions calls (concurrent)
      Stream via SSE: event: answer_a / answer_b alternating
      Each answer includes source citations
              |
   9. Response assembly:
      SSE stream closes with: {sources, thumbnails, face_matches}
```

---

## SQLite Schema Changes (v1.0 -> v2.0)

Migration `0002_v2_schema.py` must add:

### Modified Tables

**`files` — add columns:**
```sql
ALTER TABLE files ADD COLUMN file_type TEXT;          -- 'pdf','docx','image','video','code', etc.
ALTER TABLE files ADD COLUMN source_id INTEGER REFERENCES sources(id);
ALTER TABLE files ADD COLUMN indexed_at DATETIME;     -- when extraction completed (vs crawled_at)
```

**`chunks` — add columns:**
```sql
ALTER TABLE chunks ADD COLUMN chunk_type TEXT;        -- 'text','image','video_frame','face'
ALTER TABLE chunks ADD COLUMN page_num INTEGER;       -- for PDF/PPTX
ALTER TABLE chunks ADD COLUMN metadata_json TEXT;     -- JSON: sheet name, slide title, bbox, etc.
```

### New Tables

**`sources`** — replaces hardcoded `CRAWL_PATHS` config:
```sql
CREATE TABLE sources (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    source_type TEXT NOT NULL,          -- 'local' | 'ssh'
    path        TEXT NOT NULL,
    ssh_host    TEXT,
    ssh_port    INTEGER DEFAULT 22,
    ssh_user    TEXT,
    ssh_key_path TEXT,
    exclusions  TEXT,                   -- JSON array of glob patterns
    owner_id    INTEGER REFERENCES users(id),
    is_active   BOOLEAN DEFAULT 1,
    created_at  DATETIME,
    updated_at  DATETIME
);
```

**`users`** — replaces single-user env var:
```sql
CREATE TABLE users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,        -- Argon2id via pwdlib (already in use)
    is_admin      BOOLEAN DEFAULT 0,
    created_at    DATETIME,
    updated_at    DATETIME
);
```

**`groups`** — for path visibility control:
```sql
CREATE TABLE groups (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT UNIQUE NOT NULL,
    created_at DATETIME
);

CREATE TABLE user_groups (
    user_id  INTEGER REFERENCES users(id) ON DELETE CASCADE,
    group_id INTEGER REFERENCES groups(id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, group_id)
);

CREATE TABLE source_groups (
    source_id INTEGER REFERENCES sources(id) ON DELETE CASCADE,
    group_id  INTEGER REFERENCES groups(id) ON DELETE CASCADE,
    PRIMARY KEY (source_id, group_id)
);
```

**`faces`** — face detection results:
```sql
CREATE TABLE faces (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id     INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    vector_id   TEXT NOT NULL,          -- Qdrant point ID in "faces" collection
    person_name TEXT,                   -- NULL until tagged
    bbox_json   TEXT NOT NULL,          -- JSON: {x, y, w, h} in pixels
    confidence  REAL,
    created_at  DATETIME
);
```

**`embedding_model_versions`** — extend existing version tracking to cover multiple models:
```sql
CREATE TABLE embedding_model_versions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    model_type TEXT NOT NULL,           -- 'text', 'clip', 'face'
    model_name TEXT NOT NULL,
    dimension  INTEGER NOT NULL,
    recorded_at DATETIME
);
```

### Migration Strategy

The `files.source_id` FK requires populating `sources` first. Migration order:
1. Create `users`, insert default admin from `AUTH_USERNAME`/`AUTH_PASSWORD` env vars
2. Create `sources`, insert rows from `CRAWL_PATHS` env var
3. Alter `files` to add `source_id`, backfill with the migrated source row
4. Create `groups`, `user_groups`, `source_groups`
5. Create `faces`
6. Create `embedding_model_versions`, backfill from existing `chunks.embedding_model_version`

---

## New vs Modified Components — Explicit Mapping

### NEW modules (create from scratch)

| Module | Purpose |
|--------|---------|
| `app/index/pipeline.py` | Top-level indexing orchestrator — loops sources, calls service per file |
| `app/index/service.py` | Per-file indexing: extraction -> chunking -> embedding -> store |
| `app/index/scheduler.py` | APScheduler setup, wires cron to pipeline |
| `app/sources/base.py` | `SourceConnector` Protocol: `list_files()`, `read_file()` |
| `app/sources/local.py` | Wraps existing `FileScanner`, adapts to `SourceConnector` Protocol |
| `app/sources/ssh.py` | asyncssh SFTP connector |
| `app/extraction/router.py` | Dispatch table: extension -> extractor class |
| `app/extraction/text.py` | PyMuPDF, python-docx, openpyxl, python-pptx |
| `app/extraction/ocr.py` | Surya primary + pytesseract fallback, returns `(text, confidence)` |
| `app/extraction/clip.py` | open_clip image embedding (separate from text EmbeddingProvider) |
| `app/extraction/video.py` | opencv-python frame extraction (min 3, 1/min) |
| `app/extraction/face.py` | insightface detection + ArcFace embedding |
| `app/query/service.py` | Hybrid retrieval, reranking, relevance gate, LLM gen |
| `app/query/reranker.py` | sentence-transformers CrossEncoder wrapper |
| `app/query/bm25.py` | fastembed SparseTextEmbedding wrapper for Qdrant BM25 |
| `app/routers/search.py` | `POST /api/search` — SSE streaming response |
| `app/routers/index.py` | `POST /api/index/run`, `GET /api/index/status/{run_id}` |
| `app/routers/sources.py` | CRUD `/api/sources` — local and SSH |
| `app/routers/faces.py` | `POST /api/faces/search`, `PATCH /api/faces/{id}/name` |
| `app/routers/users.py` | Admin CRUD `/api/users`, `/api/groups` |
| `app/routers/open.py` | `GET /api/open?path=...` — returns OS-appropriate open URL |
| `app/providers/clip.py` | `ClipProvider` Protocol + `OpenClipProvider` implementation |
| Alembic `0002_v2_schema.py` | All schema changes described above |

### MODIFIED modules (extend existing)

| Module | What Changes |
|--------|-------------|
| `app/db/models.py` | Add `Source`, `User`, `Group`, `UserGroup`, `SourceGroup`, `Face` ORM classes. Add `file_type`, `source_id`, `indexed_at` to `File`. Add `chunk_type`, `page_num`, `metadata_json` to `Chunk` |
| `app/providers/base.py` | Add `ClipProvider` Protocol. Add `stream_generate()` to `LLMProvider` Protocol |
| `app/providers/llm/ollama.py` | Implement `stream_generate()` using httpx async streaming |
| `app/providers/factory.py` | Add `get_clip_provider()` factory function |
| `app/providers/vector_db/qdrant.py` | Add sparse vector upsert/search, add Query API hybrid search method |
| `app/crawl/service.py` | Unchanged for now — `IndexPipeline` takes over its role for full indexing; `CrawlService` remains as the file-discovery-only component that `LocalSourceConnector` delegates to |
| `app/auth/config.py` | Read users from DB instead of env vars |
| `app/auth/dependencies.py` | `get_current_user` returns full `User` ORM object (not just username string) |
| `app/main.py` | Register new routers, start APScheduler in lifespan |
| Frontend `+page.svelte` | Replace stub data with real `POST /api/search` calls + SSE handling |
| Frontend all components | Replace mock props with real API-fetched data |
| Frontend add new routes | `/sources` (DirectoryManager), `/admin` (UserManager) |

---

## Integration Points — How New Capabilities Connect to Existing Code

### 1. Content Extraction -> Existing CrawlService

`CrawlService.crawl()` currently stops at file discovery + DB record. The new `IndexPipeline` calls `CrawlService` (or reuses its logic) for the discovery + diff phase, then **passes new/modified `File` records to the extraction pipeline**. The `CrawlService` itself is not broken — it gains a `source_id` parameter to support multi-source crawling.

Integration point: `CrawlService` outputs `(new_files, modified_files, deleted_files)`. `IndexPipeline` consumes the new/modified set.

### 2. OCR / Text Extraction -> Existing EmbeddingProvider

Extraction produces `str` text. This feeds directly into the existing `EmbeddingProvider.embed(texts)` Protocol — no interface change needed. The extraction layer is a pure pre-processing step before the existing embedding call.

Integration point: `ExtractionRouter.extract(file) -> str` -> `EmbeddingProvider.embed([text])` (unchanged).

### 3. CLIP Embeddings -> Existing VectorDBProvider

CLIP embeddings are stored in a separate Qdrant collection (`image_clips`) using the existing `VectorDBProvider.upsert()` interface. The vector dimension is different (512 or 768 depending on CLIP model) but `ensure_collection(name, vector_size)` already handles this per-collection.

Integration point: `ClipProvider.embed_image(pil_image) -> list[float]` -> `VectorDBProvider.upsert("image_clips", ...)` (existing method, new collection name).

### 4. Face Embeddings -> Qdrant + SQLite

Face embeddings (ArcFace 512-dim) go to a third Qdrant collection (`faces`) via existing `VectorDBProvider.upsert()`. The `face_id` maps back to the new `faces` SQLite table for person name tagging.

Integration point: `FaceDetector.detect(image) -> list[FaceEmbedding]` -> both `VectorDBProvider.upsert("faces", ...)` and `session.add(Face(...))`.

### 5. Hybrid Search -> Modified VectorDBProvider

Qdrant's sparse vector support requires extending `VectorDBProvider`. The existing `upsert()` and `search()` methods need sparse vector variants. **Do not break the existing interface** — add new methods `upsert_sparse()` and `hybrid_search()` to the Protocol.

Integration point: `QueryService` calls `vector_db.hybrid_search(collection, dense_vector, sparse_vector, filters)` — new method on existing provider.

### 6. SSH Source Connector -> Existing FileScanner Pattern

`SSHSourceConnector` implements the same `SourceConnector` Protocol as `LocalSourceConnector`. The `IndexPipeline` receives any `SourceConnector` — it doesn't know or care if files are local or SSH. SSH files are streamed to a temp path for extraction (no persistent local copy needed).

Integration point: `SourceConnector` Protocol with `list_files() -> list[FileInfo]` and `read_file(path) -> bytes`. `LocalSourceConnector` wraps `FileScanner`. `SSHSourceConnector` wraps asyncssh.

### 7. Multi-User -> Existing Auth System

The existing `pwdlib.PasswordHash.recommended()` in `app/auth/password.py` already hashes passwords — this is good foundation. Multi-user means:
- Replace single `AUTH_USERNAME`/`AUTH_PASSWORD` env var check with DB lookup
- `get_current_user` dependency returns `User` ORM object (not just string)
- Visibility filtering in query: `WHERE source_id IN (SELECT source_id FROM source_groups sg JOIN user_groups ug ON sg.group_id = ug.group_id WHERE ug.user_id = :current_user_id)`

Integration point: `app/auth/dependencies.py` `get_current_user` becomes the central chokepoint — all routers already use it via `Depends(get_current_user)`.

### 8. Streaming LLM -> Existing LLMProvider Protocol

The existing `LLMProvider.generate(prompt: str) -> str` is synchronous. SSE streaming requires a new `stream_generate(prompt: str) -> AsyncIterator[str]` method. Add this to the Protocol without removing the sync version — mock providers keep the sync version for tests.

Integration point: `app/routers/search.py` uses `StreamingResponse` + `LLMProvider.stream_generate()`. Existing crawl/health routers unaffected.

### 9. Frontend -> Real APIs

The frontend uses SvelteKit 5 with all components built but stub data. Each component needs a corresponding API endpoint:

| Component | Replaces stub with | Endpoint |
|-----------|-------------------|----------|
| `SearchBar` | real query | `POST /api/search` (SSE) |
| `ResultsList` | real results | from SSE stream |
| `AnswerPanel` | real LLM text | from SSE stream |
| `FilterPanel` | real file types / paths | `GET /api/sources` |
| `DualAnswerLayout` | real dual answers | two concurrent SSE streams |
| New: `DirectoryManager` | sources list | `GET/POST/DELETE /api/sources` |
| New: `IndexStatus` | indexing progress | `GET /api/index/status` |

---

## Build Order (Dependency Graph)

The ordering is dictated by hard runtime dependencies: you cannot search data that hasn't been indexed, and you cannot index without a schema.

```
Phase 1: Schema + Auth Foundation  [no other deps]
  ├── Alembic migration 0002 (all new tables)
  ├── SQLAlchemy ORM models for new tables
  ├── Multi-user auth: users table, update get_current_user
  └── Sources CRUD: /api/sources endpoint

Phase 2: Content Extraction  [depends on: Phase 1 schema]
  ├── Text extractor (PDF, DOCX, XLSX, PPTX, plain text)
  ├── OCR extractor (Surya + Tesseract fallback)
  ├── File-type-aware chunking engine
  └── ExtractionRouter (dispatch by extension)
  NOTE: Can be tested standalone without Qdrant — extract to string, verify output

Phase 3: Full Text Indexing Pipeline  [depends on: Phase 1 + 2]
  ├── SourceConnector Protocol + LocalSourceConnector (wraps FileScanner)
  ├── IndexerService: extraction -> chunking -> text embedding -> Qdrant upsert
  ├── Extend VectorDBProvider: sparse vector methods for BM25
  ├── /api/index/run endpoint + APScheduler setup
  └── Verify: POST /api/index/run -> chunks appear in Qdrant

Phase 4: Text Search + Basic Query Pipeline  [depends on: Phase 3]
  ├── BM25 sparse embedding (fastembed)
  ├── Hybrid search (dense + sparse, RRF fusion)
  ├── Cross-encoder reranker
  ├── Relevance gate
  ├── LLM generation (sync first, streaming later)
  ├── /api/search endpoint (non-streaming first)
  └── Verify: end-to-end text query returns real results

Phase 5: Frontend Wiring  [depends on: Phase 4]
  ├── Replace stub data in SearchBar, ResultsList, AnswerPanel
  ├── Add SSE streaming to LLM response display
  ├── Wire FilterPanel to /api/sources
  ├── Add DirectoryManager page (/sources)
  └── Add local file opener (/api/open)

Phase 6: Image + Video Pipeline  [depends on: Phase 3, parallel with 5]
  ├── CLIP provider (open_clip)
  ├── Image extractor (OCR text + CLIP embedding)
  ├── Video frame extractor (opencv-python)
  ├── Qdrant "image_clips" collection
  └── Wire image results into /api/search response

Phase 7: Face Pipeline  [depends on: Phase 6]
  ├── InsightFace detector + ArcFace embedding
  ├── Qdrant "faces" collection + SQLite faces table
  ├── /api/faces/search and /api/faces/{id}/name endpoints
  └── Wire face search into frontend

Phase 8: SSH Source Connector  [depends on: Phase 3, parallel with 6]
  ├── asyncssh SFTP connector
  ├── SSHSourceConnector implements SourceConnector Protocol
  └── Wire into /api/sources (source_type='ssh')

Phase 9: Multi-User + Groups  [depends on: Phase 1, can parallel with 6-8]
  ├── Groups CRUD: /api/groups, /api/users
  ├── source_groups visibility enforcement in QueryService
  └── Admin UI in frontend
```

**Rationale for this ordering:**
- Phase 1 first because every other phase touches the schema or auth
- Phase 2 before 3 because indexing requires extraction — but extraction is testable without a running Qdrant
- Phase 4 before 5 because the frontend needs real API endpoints to call
- Phases 6, 7, 8 can run in parallel after Phase 3 — they are additive retrieval paths, not blocking
- Phase 9 can run in parallel with 6-8 since the schema is set up in Phase 1

---

## ARM64 / Jetson Constraints

The Jetson Xavier is the most constrained target. Each new component needs a compatibility flag:

| Component | Library | Jetson Xavier Status | Mitigation |
|-----------|---------|---------------------|------------|
| Text embedding | sentence-transformers | Confirmed working (v1.0 shipped) | Use `all-MiniLM-L6-v2` + ONNX |
| Text extraction | PyMuPDF, python-docx, openpyxl | Pure Python / no GPU — confirmed safe | None needed |
| OCR | Surya | **UNKNOWN — no Jetson wheels confirmed**. Surya depends on PyTorch which requires JetPack PyTorch wheels | Tesseract (pytesseract) is the confirmed fallback; set `OCR_BACKEND=tesseract` in `compose.jetson.yml` |
| CLIP embeddings | open_clip | Depends on PyTorch — works if JetPack PyTorch is installed, but `open-clip-torch` wheel may need source build | Test on target; fallback: skip CLIP on Xavier, index images as OCR-only |
| Video frames | opencv-python | `opencv-python-headless` ARM64 wheels available on PyPI | Use headless variant, skip GPU codecs |
| Face detection | insightface | ONNX Runtime has ARM64 Linux wheels (confirmed `onnxruntime` 1.x). InsightFace uses ONNX — **should work on CPU mode**; GPU mode requires testing with JetPack CUDA | Set `INSIGHTFACE_PROVIDER=cpu` in `compose.jetson.yml`; test GPU after confirming ONNX CUDA EP availability |
| BM25 sparse | fastembed | Pure Python ONNX-based — same constraint as ONNX Runtime ARM64 | Should work; verify wheel availability |
| Cross-encoder | sentence-transformers | Same as text embedding — confirmed viable | Use smallest model: `cross-encoder/ms-marco-MiniLM-L-6-v2` |
| SSH connector | asyncssh | Pure Python — no architecture dependency | No issues expected |
| Hybrid search | qdrant-client | Qdrant server ARM64 Docker image available | Verify with `docker pull qdrant/qdrant:latest` on Jetson |

**Jetson strategy summary:**
- Docker Compose overlay `compose.jetson.yml` should set: `OCR_BACKEND=tesseract`, `CLIP_ENABLED=false` (until verified), `INSIGHTFACE_DEVICE=cpu`
- Hardware profile detection (`app/hardware.py`) already exists — extend it to set these env vars automatically based on detected tier
- Defer Surya and CLIP on Jetson until wheels are verified with the target JetPack version

---

## Anti-Patterns to Avoid

### Anti-Pattern 1: Content in Vector DB Payloads

The architecture decision from v1.0 holds: Qdrant stores `file_path + chunk_position`, not chunk text. Do not put extracted text into Qdrant payloads beyond short preview strings (max 200 chars for result display). Full content is read at query time.

**Why it matters more in v2.0:** CLIP embeddings and face embeddings add more collections. If text is duplicated in payloads, the vector DB balloons. With 100K files averaging 50 chunks, 200-char previews add ~1GB; full chunk text would add 10-50GB.

### Anti-Pattern 2: Blocking Extraction in Request Handlers

Extraction (especially OCR and face detection) takes seconds per file. Never call extraction code inside a FastAPI request handler — always run via background task or APScheduler. The `POST /api/index/run` endpoint returns a `run_id` immediately and streams progress via `GET /api/index/status/{run_id}` (SSE).

### Anti-Pattern 3: Single Qdrant Collection for All Embedding Types

Text embeddings (384d or 768d), CLIP embeddings (512d), and face embeddings (512d) are incompatible vector spaces. They must go into separate Qdrant collections. The existing `VectorDBProvider.ensure_collection(name, vector_size)` already handles this — use it correctly.

### Anti-Pattern 4: Breaking Existing Provider Protocol

The `EmbeddingProvider`, `LLMProvider`, and `VectorDBProvider` Protocols are used in tests via mock implementations. When adding new methods (like `stream_generate` or `hybrid_search`), add them as optional with `typing.Protocol` default implementations or define separate extended protocols. Do not remove existing protocol methods — that breaks mock providers and all tests.

### Anti-Pattern 5: Tight Coupling Between IndexPipeline and SourceType

The `IndexPipeline` must receive any `SourceConnector` without knowing the type. SSH paths and local paths go through identical extraction/chunking/embedding steps. The `SourceConnector` abstraction is what enables adding new source types (e.g., S3, WebDAV) without touching the pipeline.

### Anti-Pattern 6: Schema Migration Without Data Migration

When adding `source_id` FK to `files`, existing rows will have `NULL` source_id. This breaks visibility queries. The migration must: (1) create a default source from `CRAWL_PATHS` env var, (2) backfill `files.source_id` before making the FK `NOT NULL`.

---

## Scalability Considerations

| Concern | Current (v2.0 start) | At 10K files | At 100K files |
|---------|---------------------|-------------|---------------|
| Index time (text only) | N/A — not built | ~30min GPU | ~5-8hrs incremental |
| Index time (with OCR) | N/A | 2-4hrs | Days (GPU-only) |
| Qdrant memory (text chunks) | 0 | ~200MB | ~2GB |
| Qdrant memory (CLIP images) | 0 | ~50MB | ~500MB |
| Query latency (hybrid) | N/A | <500ms | <1s with HNSW |
| SQLite size | ~1MB | ~50MB | ~500MB |
| Concurrent users | 1 (v1.0) | 3-5 acceptable | Need connection pooling |
| Face DB size | 0 | Linear in #faces | ANN index in Qdrant sufficient |

SQLite stays appropriate through 100K files. No PostgreSQL migration needed for v2.0 scope.

---

## Sources

- Direct code inspection: `backend/app/` v1.0 codebase (March 2026)
- Qdrant hybrid search documentation: [https://qdrant.tech/articles/hybrid-search/](https://qdrant.tech/articles/hybrid-search/)
- Qdrant BM42/sparse vectors: [https://qdrant.tech/articles/bm42/](https://qdrant.tech/articles/bm42/)
- Qdrant FastEmbed hybrid search tutorial: [https://qdrant.tech/documentation/tutorials-search-engineering/hybrid-search-fastembed/](https://qdrant.tech/documentation/tutorials-search-engineering/hybrid-search-fastembed/)
- ONNX Runtime ARM64 wheels: [https://onnxruntime.ai/docs/install/](https://onnxruntime.ai/docs/install/)
- InsightFace ONNX on ARM64 (community): [https://github.com/deepinsight/insightface/issues/948](https://github.com/deepinsight/insightface/issues/948)
- asyncssh documentation: [https://asyncssh.readthedocs.io/](https://asyncssh.readthedocs.io/)
- argon2-cffi (password hashing): [https://argon2-cffi.readthedocs.io/](https://argon2-cffi.readthedocs.io/)
- open_clip PyPI: [https://pypi.org/project/open-clip-torch/](https://pypi.org/project/open-clip-torch/)
