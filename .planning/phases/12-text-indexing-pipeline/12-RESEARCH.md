# Phase 12: Text Indexing Pipeline - Research

**Researched:** 2026-03-12
**Domain:** End-to-end indexing pipeline, APScheduler, Qdrant hybrid vectors (dense + BM25 sparse), LocalSourceConnector, incremental hash/mtime indexing, FastAPI background scheduling
**Confidence:** HIGH

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| INDX-01 | Indexer service runs the full 9-stage pipeline (discovery → extraction → OCR → CLIP embedding → face detection → chunking → text embedding → vector upsert → metadata upsert) as a separate offline service | IndexerService class calling ExtractorDispatcher (Phase 11), EmbeddingProvider, and VectorDBProvider in sequence; stages 4–5 (CLIP/face) are pass-through stubs at this phase |
| INDX-02 | DB stores file path + metadata + vector collection references only — no raw content; content re-read from disk at query time | Chunk.vector_id already in schema; confirmed by STATE.md pattern; no raw text fields should be written to SQLite |
| INDX-03 | User can trigger a manual index run via API (per source or all sources) | New POST `/api/index/run` and `/api/index/run/{source_id}` endpoints in a new `indexer` router; IndexerService.run_source() and run_all_sources() |
| INDX-04 | Indexer runs on configurable schedule (APScheduler, default interval configurable per source) | APScheduler 3.x BackgroundScheduler; interval trigger; scheduler started in FastAPI lifespan; per-source interval stored on Source model or env config |
| INDX-05 | Indexer performs incremental indexing — only processes files changed since last run (hash + mtime) | CrawlService already tracks content_hash + mtime; IndexerService reads File.content_hash + File.mtime before deciding to re-extract and re-embed |
| INDX-06 | Indexer exposes health/status endpoint showing per-source progress, last run time, file counts, and error log | New GET `/api/index/status` endpoint; in-memory status dict or IndexRun records queried from DB |
| SRCS-01 | Indexer can index files from local filesystem paths via LocalSourceConnector | LocalSourceConnector wraps FileScanner for a given Source record; Source.source_type == "local" |
| SRCS-03 | Each source records which machine it belongs to (hostname), enabling per-machine path tracking in the UI | Source.hostname column already present in models.py; LocalSourceConnector populates it with socket.gethostname() at source registration time or at first index run |
</phase_requirements>

---

## Summary

Phase 12 wires the extraction layer (Phase 11) to the embedding and vector storage layers through a new `IndexerService`. The service is the central orchestrator that: (1) discovers files from registered `Source` records via `LocalSourceConnector`, (2) compares file hash/mtime against the DB to skip unchanged files, (3) calls `ExtractorDispatcher.extract()` on changed files, (4) chunks and embeds the extracted text using the existing `EmbeddingProvider` abstraction, (5) upserts dense vectors to Qdrant alongside BM25 sparse vectors, and (6) records vector IDs as `Chunk` rows in SQLite. CLIP and face stages (pipeline positions 4–5) are stubs at this phase — the indexer declares those slots but does not fill them until Phases 14–15.

The scheduler requirement (INDX-04) uses APScheduler 3.x `BackgroundScheduler` because APScheduler 4.x remains in pre-release and is explicitly flagged as unsuitable for production. The scheduler is started inside FastAPI's `lifespan` context manager and stopped on shutdown. Per-source schedule intervals are read from environment config or a Source-level field. For BM25 sparse vectors, the `fastembed` library (`Qdrant/bm25` model) generates token-frequency sparse embeddings client-side, and the Qdrant collection is created with `SparseVectorParams(modifier=Modifier.IDF)` so the server handles IDF weighting automatically — this is the critical configuration noted in STATE.md.

Incremental indexing is straightforward because `CrawlService` (Phase 6/10) already tracks `content_hash` and `mtime` per file. The indexer queries the `files` table before extraction: if `mtime` is unchanged, the file is skipped entirely; if `mtime` changed but `content_hash` is unchanged (clock drift), the embedding step is also skipped. Only genuinely changed files need re-extraction and re-embedding. This satisfies INDX-05 without new infrastructure.

**Primary recommendation:** Build `IndexerService` as a standalone, provider-injected class in `backend/app/indexer/`. Wire it to FastAPI via two new endpoints (manual trigger + status) and register it with APScheduler 3.x inside the existing lifespan function. Do NOT modify `CrawlService` — the indexer calls the crawler first to discover/update `files` records, then applies the embedding pipeline only to changed files.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| APScheduler | 3.11.x (NOT 4.x) | Background periodic execution of index runs | 3.x is production-stable; 4.x is pre-release and breaks API; 3.x `BackgroundScheduler` integrates cleanly with FastAPI lifespan |
| fastembed | latest (via `qdrant-client[fastembed]`) | BM25 sparse vector generation using `Qdrant/bm25` model | Official Qdrant-maintained sparse model; zero-dependency integration with qdrant-client; IDF handled server-side |
| qdrant-client | 1.17.0 (already in pyproject.toml) | Upsert dense + sparse vectors; create collections with IDF modifier | Already a project dependency; sparse vector API stable since qdrant-client 1.7+ |
| sentence-transformers | 5.2.3 (already in pyproject.toml) | Dense text embeddings via `EmbeddingProvider` abstraction | Already integrated; accessed through `providers/factory.py`, not directly |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| socket (stdlib) | — | `socket.gethostname()` to populate `Source.hostname` | Called by `LocalSourceConnector` at first index run to satisfy SRCS-03 |
| hashlib (stdlib) | — | `hashlib.file_digest()` for incremental hash checking | Already used in `crawl/scanner.py`; IndexerService reuses `compute_hash` from there |
| uuid (stdlib) | — | Generate stable Qdrant point IDs from file_id + chunk_index | Use `uuid.uuid5(NAMESPACE_URL, f"{file_id}:{chunk_index}")` for idempotent upserts |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| APScheduler 3.x | APScheduler 4.x | 4.x pre-release; API unstable; docs explicitly warn "do NOT use in production" |
| APScheduler 3.x | Celery + Redis | Overkill for a single-machine personal search tool; adds Redis dependency and worker process complexity |
| APScheduler 3.x | `asyncio.create_task` loop | Simpler but loses cron/interval trigger, persistence, and job inspection APIs needed for INDX-06 |
| fastembed Qdrant/bm25 | SPLADE model | SPLADE requires neural model inference; BM25 is deterministic, faster, and lighter; appropriate for personal search at this scale |
| fastembed Qdrant/bm25 | Full-text payload index in Qdrant | Qdrant's built-in full-text index uses its own tokenizer, not BM25 scoring; cannot be combined with RRF fusion for Phase 13 |

**Installation:**
```bash
uv add apscheduler
uv add "qdrant-client[fastembed]"
# apscheduler 3.x is the stable line — confirm with: pip index versions apscheduler
```

---

## Architecture Patterns

### Recommended Project Structure

```
backend/app/indexer/
├── __init__.py              # exports: IndexerService, LocalSourceConnector
├── service.py               # IndexerService — orchestrates all 9 pipeline stages
├── connector.py             # LocalSourceConnector — wraps FileScanner for a Source record
├── embedding.py             # EmbedPipeline — batched dense + sparse embedding + upsert
├── scheduler.py             # build_scheduler() — creates BackgroundScheduler, registers jobs
└── status.py                # IndexRunStatus dataclass — in-memory status tracking

backend/app/routers/indexer.py  # New router: POST /index/run, POST /index/run/{source_id}, GET /index/status
```

### Pattern 1: IndexerService — 9-stage pipeline

**What:** Single method `run_source(source_id)` orchestrates all stages for a single source. Called by manual trigger and by scheduler.
**When to use:** All index runs — scheduled or manual — go through this method.

```python
# Source: project design, wiring Phase 11 ExtractorDispatcher + providers/factory.py
from pathlib import Path
from sqlalchemy.orm import Session
from app.extraction import ExtractorDispatcher, ExtractionResult
from app.providers.base import EmbeddingProvider, VectorDBProvider
from app.db.models import Source, File, Chunk
from app.indexer.connector import LocalSourceConnector
from app.indexer.embedding import EmbedPipeline

class IndexerService:
    def __init__(
        self,
        session: Session,
        extractor: ExtractorDispatcher,
        embedder: EmbeddingProvider,
        vector_db: VectorDBProvider,
    ) -> None:
        self._session = session
        self._extractor = extractor
        self._embedder = embedder
        self._vector_db = vector_db

    def run_source(self, source_id: int) -> dict:
        """Run full pipeline for one source. Returns stats dict."""
        source = self._session.get(Source, source_id)
        connector = LocalSourceConnector(source)
        # Stage 1: Discovery
        files = connector.discover()
        stats = {"processed": 0, "skipped": 0, "errors": 0}
        for file_path in files:
            try:
                file_record = self._get_or_create_file(file_path, source_id)
                if not self._needs_reindex(file_path, file_record):
                    stats["skipped"] += 1
                    continue
                # Stage 2: Extraction (includes OCR stage 3 internally)
                result: ExtractionResult = self._extractor.extract(file_path)
                if result.error:
                    stats["errors"] += 1
                    continue
                # Stages 4-5: CLIP/face — stubs, pass-through in this phase
                # Stage 6: Chunking — already done by ExtractorDispatcher (ChunkingService)
                # Stages 7-9: Embed + upsert + metadata
                self._embed_and_store(file_record, result)
                stats["processed"] += 1
            except Exception as exc:
                logger.warning("Indexer error on %s: %s", file_path, exc)
                stats["errors"] += 1
        self._session.commit()
        return stats
```

### Pattern 2: Incremental indexing — hash + mtime gate

**What:** Before extraction, compare file's current mtime against the DB record. Skip if unchanged.
**When to use:** Every file discovered by the connector. This satisfies INDX-05.

```python
# Source: project design, extending CrawlService pattern from crawl/service.py
import hashlib
from pathlib import Path
from app.db.models import File
from app.crawl.scanner import compute_hash

def _needs_reindex(self, path: Path, file_record: File | None) -> bool:
    """Return True if the file must be re-extracted and re-embedded."""
    if file_record is None:
        return True  # New file — always index
    stat = path.stat()
    if file_record.mtime == stat.st_mtime:
        return False  # Fast path: mtime unchanged
    # mtime changed — verify content hash
    current_hash = compute_hash(path)
    if current_hash == file_record.content_hash:
        # Clock drift — update mtime but skip re-embedding
        file_record.mtime = stat.st_mtime
        return False
    # Content genuinely changed
    file_record.content_hash = current_hash
    file_record.mtime = stat.st_mtime
    return True
```

### Pattern 3: Dense + BM25 sparse upsert to Qdrant

**What:** For each chunk, generate a dense embedding and a BM25 sparse embedding, then upsert both to Qdrant in a single `PointStruct`. The collection must be created with `SparseVectorParams(modifier=Modifier.IDF)` — this is a project-level locked decision from STATE.md.
**When to use:** Every chunk that passes the extraction + chunking stages.

```python
# Source: qdrant-client 1.17.0 + fastembed Qdrant/bm25 + STATE.md BM25 note
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, VectorParams, SparseVectorParams, Modifier,
    PointStruct, SparseVector,
)
from fastembed import SparseTextEmbedding
import uuid

DENSE_COLLECTION = "text_chunks"
DENSE_DIM = 768  # nomic-embed-text-v1.5 produces 768-dim vectors

def ensure_hybrid_collection(client: QdrantClient) -> None:
    """Create the collection with both dense and BM25 sparse configs if absent."""
    if not client.collection_exists(DENSE_COLLECTION):
        client.create_collection(
            collection_name=DENSE_COLLECTION,
            vectors_config={"dense": VectorParams(size=DENSE_DIM, distance=Distance.COSINE)},
            sparse_vectors_config={
                "bm25": SparseVectorParams(modifier=Modifier.IDF)
                # CRITICAL: Modifier.IDF must be set at collection creation.
                # Omitting it causes BM25 keyword search to silently degrade (STATE.md decision).
            },
        )

def upsert_chunk(
    client: QdrantClient,
    sparse_model: SparseTextEmbedding,
    embedder,            # EmbeddingProvider
    file_id: int,
    chunk_index: int,
    text: str,
    payload: dict,
) -> str:
    """Upsert one chunk with dense + sparse vectors. Returns the Qdrant point UUID."""
    # Deterministic point ID: same file+chunk always maps to same UUID (idempotent upsert)
    point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{file_id}:{chunk_index}"))
    # Dense embedding
    dense_vec = embedder.embed([text])[0]
    # BM25 sparse embedding
    sparse_result = list(sparse_model.embed([text]))[0]
    client.upsert(
        collection_name=DENSE_COLLECTION,
        points=[
            PointStruct(
                id=point_id,
                vector={
                    "dense": dense_vec,
                    "bm25": SparseVector(
                        indices=sparse_result.indices.tolist(),
                        values=sparse_result.values.tolist(),
                    ),
                },
                payload=payload,
            )
        ],
    )
    return point_id
```

### Pattern 4: APScheduler 3.x with FastAPI lifespan

**What:** Create a `BackgroundScheduler`, add one interval job per source, start it inside the lifespan context, and stop it on shutdown.
**When to use:** Every FastAPI startup — the scheduler must be alive while the app runs.

```python
# Source: APScheduler 3.x docs (apscheduler.readthedocs.io/en/3.x/userguide.html)
from apscheduler.schedulers.background import BackgroundScheduler
from contextlib import asynccontextmanager
from fastapi import FastAPI

_scheduler: BackgroundScheduler | None = None

def build_scheduler(index_all_sources_fn) -> BackgroundScheduler:
    scheduler = BackgroundScheduler()
    interval_hours = int(os.getenv("INDEX_INTERVAL_HOURS", "24"))
    scheduler.add_job(
        index_all_sources_fn,
        trigger="interval",
        hours=interval_hours,
        id="index_all_sources",
        replace_existing=True,  # Safe to restart without duplicate jobs
    )
    return scheduler

@asynccontextmanager
async def lifespan(app: FastAPI):
    global _scheduler
    # ... existing hardware/DB setup ...
    _scheduler = build_scheduler(run_all_sources)
    _scheduler.start()
    yield
    if _scheduler:
        _scheduler.shutdown(wait=False)  # Don't block on graceful shutdown
```

### Pattern 5: LocalSourceConnector

**What:** Wraps `FileScanner` for a single `Source` record; populates `Source.hostname` if absent.
**When to use:** `IndexerService.run_source()` instantiates this for the given source.

```python
# Source: project design — extends crawl/scanner.py pattern
import socket
from pathlib import Path
from sqlalchemy.orm import Session
from app.db.models import Source
from app.crawl.scanner import FileScanner
from app.crawl.config import DEFAULT_EXCLUSIONS

class LocalSourceConnector:
    def __init__(self, source: Source, session: Session) -> None:
        self._source = source
        self._session = session

    def discover(self) -> list[Path]:
        """Return all eligible files under source.path. Sets hostname if absent."""
        if self._source.hostname is None:
            self._source.hostname = socket.gethostname()
            self._session.flush()
        scanner = FileScanner(exclusions=list(DEFAULT_EXCLUSIONS))
        return scanner.scan(Path(self._source.path))
```

### Pattern 6: Qdrant payload structure for Phase 13 query compatibility

**What:** The payload stored on each Qdrant point determines what Phase 13 (search/query pipeline) can filter and display. Use a consistent payload schema now.
**When to use:** Every `PointStruct` upserted by the indexer.

```python
# Source: project design — payload fields needed by Phase 13 QURY-01 + USER-01
payload = {
    "file_id": file_record.id,                  # SQLite FK for metadata join
    "source_id": file_record.source_id,          # For USER-01 permission filtering
    "file_path": str(file_record.path),          # For display and file-opener (UI-08)
    "chunk_index": chunk.chunk_index,            # For context assembly (QURY-03)
    "mime_type": result.mime_type,               # For type-based filtering (UI-09)
    "chunk_metadata": chunk.metadata,           # page/slide/row/language metadata
}
```

### Anti-Patterns to Avoid

- **Do not store raw text in Qdrant payloads or SQLite.** INDX-02 is explicit: no raw content in DB. Content re-read from disk at query time. Payload keys must not include `"text"`.
- **Do not use APScheduler 4.x.** The docs explicitly say "do NOT use in production." Use 3.x.
- **Do not use non-deterministic UUIDs for Qdrant point IDs.** `uuid.uuid4()` (random) means re-running the indexer creates duplicate points. Use `uuid.uuid5(NAMESPACE_URL, f"{file_id}:{chunk_index}")` for idempotent upserts.
- **Do not call `ensure_collection` on every upsert.** Call it once at IndexerService startup or when a new source is first indexed. `collection_exists()` is a network call.
- **Do not forget `Modifier.IDF` in `SparseVectorParams`.** If omitted, BM25 keyword search silently returns degraded scores. Recorded in STATE.md as a project-level locked decision.
- **Do not delete old Chunk rows before confirming the new upsert succeeded.** Delete-then-fail leaves the file with no embeddings. Use upsert-then-update pattern: upsert to Qdrant first, then update the SQLite Chunk record.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| BM25 sparse tokenization | Custom TF-IDF tokenizer | `fastembed.SparseTextEmbedding("Qdrant/bm25")` | BM25 token hashing, stop-word handling, and frequency normalization are subtle; fastembed handles all of it |
| IDF weighting | Store per-term document counts in SQLite | `SparseVectorParams(modifier=Modifier.IDF)` in Qdrant | Qdrant maintains global IDF stats atomically as points are added/removed; hand-rolled IDF goes stale on deletions |
| Deterministic point ID generation | Custom UUID scheme | `uuid.uuid5(NAMESPACE_URL, key)` | uuid5 is content-addressed — same input always produces same UUID — enabling idempotent upserts |
| Batch processing loop with error isolation | Try/except per file, fail-all | Per-file try/except + stats accumulation | One corrupt file must not fail the entire source run |
| Scheduler lifecycle | Manual threading.Timer loop | APScheduler BackgroundScheduler | Thread management, jitter avoidance, job inspection APIs, restart safety |

**Key insight:** The BM25 + IDF combination is particularly dangerous to hand-roll because IDF values change whenever documents are added or deleted. Qdrant's built-in IDF modifier recalculates continuously without any extra maintenance code.

---

## Common Pitfalls

### Pitfall 1: Non-deterministic Qdrant point IDs cause duplicates
**What goes wrong:** After re-running the indexer on unchanged content, Qdrant accumulates duplicate points per chunk, degrading search quality.
**Why it happens:** The existing `QdrantVectorDBProvider.upsert()` uses `uuid.uuid4()` (random). Each run generates new UUIDs.
**How to avoid:** The Phase 12 indexer's `EmbedPipeline` must NOT use `QdrantVectorDBProvider.upsert()` directly — it must call `qdrant_client.upsert()` with deterministic IDs computed as `uuid.uuid5(NAMESPACE_URL, f"{file_id}:{chunk_index}")`.
**Warning signs:** Qdrant collection grows unboundedly on repeated index runs of the same files.

### Pitfall 2: Missing `Modifier.IDF` on sparse vector collection
**What goes wrong:** BM25 keyword scores are flat (all tokens weighted equally), making keyword search nearly useless.
**Why it happens:** If the collection is created without `SparseVectorParams(modifier=Modifier.IDF)`, Qdrant does not apply IDF weighting.
**How to avoid:** Always create the collection with the IDF modifier. This is a locked STATE.md decision.
**Warning signs:** Keyword searches return results where common stop-word-heavy chunks rank equally with specific terminology matches.

### Pitfall 3: Blocking the FastAPI event loop with synchronous indexing
**What goes wrong:** Long index runs (large file sets) block FastAPI from serving requests.
**Why it happens:** `IndexerService.run_source()` is synchronous CPU/IO work. If called directly in a FastAPI endpoint handler, it blocks the event loop.
**How to avoid:** Two options: (a) run index via `BackgroundTasks` (FastAPI's built-in, fire-and-forget), or (b) wrap in `asyncio.get_event_loop().run_in_executor(None, ...)`. Option (a) is simpler; use it for manual trigger. The scheduler runs in the APScheduler thread pool — separate from the event loop, no blocking concern there.
**Warning signs:** POST `/api/index/run` never returns; other endpoints timeout during a large index run.

### Pitfall 4: Re-indexing every file on every scheduled run
**What goes wrong:** Scheduled runs take as long as a full initial index, even when nothing changed.
**Why it happens:** Skipping the `mtime`/`hash` check means every file is extracted and re-embedded on every run.
**How to avoid:** The `_needs_reindex()` check (Pattern 2) is mandatory for every file. The fast path (`mtime` unchanged) skips both extraction and embedding in O(1) DB read.
**Warning signs:** Scheduled runs take proportionally to file count, not proportionally to changed file count.

### Pitfall 5: Chunk records in SQLite orphaned after re-index
**What goes wrong:** After re-indexing a changed file, the old Chunk rows remain in SQLite pointing to stale Qdrant vector IDs. New Chunk rows are added. Queries join against the wrong chunk.
**Why it happens:** The indexer adds new Chunk rows for a file without deleting the old ones first.
**How to avoid:** On re-index of an existing file, delete all `Chunk` rows for that `file_id` before writing new ones. The `Chunk` model has `cascade="all, delete-orphan"` from the `File` side — trigger cascade by removing and re-adding chunks explicitly, or `DELETE FROM chunks WHERE file_id = ?`.
**Warning signs:** Chunk count in SQLite grows on each re-index of modified files; `Chunk.chunk_index` values repeat per file.

### Pitfall 6: APScheduler 4.x breaking API
**What goes wrong:** Code written against APScheduler 4.x pre-release breaks between patch versions.
**Why it happens:** APScheduler docs explicitly state 4.x "may change in a backwards incompatible fashion without any migration pathway."
**How to avoid:** Pin to `apscheduler>=3.11,<4.0` in `pyproject.toml`.
**Warning signs:** Import errors after `uv update` (4.x removes `BackgroundScheduler` from `apscheduler.schedulers.background`).

### Pitfall 7: `Source.hostname` never populated (SRCS-03 silently missed)
**What goes wrong:** The `hostname` column remains `NULL` for all sources, breaking per-machine path tracking in the UI.
**Why it happens:** `LocalSourceConnector.discover()` is not explicitly responsible for setting hostname if left unimplemented.
**How to avoid:** `LocalSourceConnector` checks `source.hostname is None` and calls `socket.gethostname()` on first run. This is the natural place — the connector knows it is local and knows the machine.
**Warning signs:** `SELECT hostname FROM sources WHERE source_type='local'` returns all NULLs.

---

## Code Examples

Verified patterns from official sources:

### APScheduler 3.x: BackgroundScheduler with interval trigger
```python
# Source: APScheduler 3.x docs — apscheduler.readthedocs.io/en/3.x/userguide.html
from apscheduler.schedulers.background import BackgroundScheduler

scheduler = BackgroundScheduler()
scheduler.add_job(
    my_job_function,
    trigger="interval",
    hours=24,
    id="index_all_sources",
    replace_existing=True,
)
scheduler.start()
# Later:
scheduler.shutdown(wait=False)
```

### Qdrant: Create collection with dense + BM25 sparse vectors
```python
# Source: qdrant.tech/documentation/guides/text-search/ + qdrant.tech/blog/qdrant-1.10.x/
from qdrant_client import QdrantClient
from qdrant_client.models import (
    VectorParams, SparseVectorParams, Modifier, Distance
)

client = QdrantClient(host="localhost", port=6333)
client.create_collection(
    collection_name="text_chunks",
    vectors_config={
        "dense": VectorParams(size=768, distance=Distance.COSINE)
    },
    sparse_vectors_config={
        "bm25": SparseVectorParams(modifier=Modifier.IDF)
    },
)
```

### fastembed: Generate BM25 sparse embeddings
```python
# Source: huggingface.co/Qdrant/bm25 + github.com/qdrant/fastembed
from fastembed import SparseTextEmbedding

model = SparseTextEmbedding(model_name="Qdrant/bm25")
results = list(model.embed(["The quick brown fox"]))
# results[0].indices → array of token hashes
# results[0].values  → array of TF weights (IDF applied server-side by Qdrant)
```

### Qdrant: Upsert point with both dense + sparse vectors
```python
# Source: qdrant-client 1.17.0 Python API
from qdrant_client.models import PointStruct, SparseVector
import uuid

point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{file_id}:{chunk_index}"))
client.upsert(
    collection_name="text_chunks",
    points=[
        PointStruct(
            id=point_id,
            vector={
                "dense": dense_embedding,    # list[float], length 768
                "bm25": SparseVector(
                    indices=sparse_result.indices.tolist(),
                    values=sparse_result.values.tolist(),
                ),
            },
            payload={
                "file_id": file_id,
                "source_id": source_id,
                "file_path": str(file_path),
                "chunk_index": chunk_index,
                "mime_type": mime_type,
                "chunk_metadata": chunk_metadata,
            },
        )
    ],
)
```

### LocalSourceConnector: Discover files for a source and stamp hostname
```python
# Source: project design — extends crawl/scanner.py FileScanner
import socket
from pathlib import Path
from app.crawl.scanner import FileScanner
from app.crawl.config import DEFAULT_EXCLUSIONS

class LocalSourceConnector:
    def __init__(self, source, session) -> None:
        self._source = source
        self._session = session

    def discover(self) -> list[Path]:
        if self._source.hostname is None:
            self._source.hostname = socket.gethostname()
            self._session.flush()
        scanner = FileScanner(exclusions=list(DEFAULT_EXCLUSIONS))
        return scanner.scan(Path(self._source.path))
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Store full extracted text in DB | Store only vector IDs + metadata; re-read from disk at query time | REQUIREMENTS.md INDX-02 | No stale copies; eliminates storage doubling |
| Per-file BM25 scoring (TF-IDF in application) | Server-side IDF via `SparseVectorParams(modifier=Modifier.IDF)` | Qdrant 1.10 (2024) | IDF automatically stays current as documents are added/removed |
| Random `uuid.uuid4()` Qdrant point IDs | Deterministic `uuid.uuid5(NAMESPACE_URL, key)` | Phase 12 design decision | Idempotent upserts — re-indexing unchanged content is a no-op in Qdrant |
| APScheduler 3.x `@app.on_event` startup | APScheduler 3.x with FastAPI lifespan context manager | FastAPI 0.95+ (2023) | `@app.on_event` is deprecated; lifespan is the current pattern |

**Deprecated/outdated:**
- `@app.on_event("startup")` / `@app.on_event("shutdown")`: Deprecated in FastAPI 0.95. Use `@asynccontextmanager lifespan` instead. The existing `main.py` already uses the lifespan pattern.
- APScheduler 4.x for production: Pre-release; explicitly unsafe per maintainer docs.
- `QdrantVectorDBProvider.upsert()` with `uuid.uuid4()`: The existing provider generates random IDs. Phase 12 indexer must bypass this method and call `qdrant_client.upsert()` directly with deterministic IDs, or the provider's `upsert()` signature must be extended to accept explicit IDs.

---

## Open Questions

1. **VectorDBProvider.upsert() ID handling**
   - What we know: The existing `QdrantVectorDBProvider.upsert()` ignores the `ids` parameter and generates `uuid.uuid4()` internally. Phase 12 needs deterministic IDs.
   - What's unclear: Whether to (a) fix `QdrantVectorDBProvider.upsert()` to use the provided `ids`, or (b) create a new `upsert_with_ids()` method, or (c) have the indexer call `qdrant_client` directly bypassing the provider.
   - Recommendation: Fix the existing `upsert()` to honour the `ids` parameter. The signature already accepts `ids: list[str]` — it just doesn't use them. This is a one-line fix with no downstream breakage.

2. **Embedding vector dimension**
   - What we know: The project uses `nomic-ai/nomic-embed-text-v1.5` (768-dim) as the default. `EMBEDDING_MODEL` env var can override.
   - What's unclear: The collection must be created with the correct dimension. If the model changes, the collection must be recreated.
   - Recommendation: Read `EMBEDDING_MODEL` at `ensure_hybrid_collection()` time, derive dimension by doing a single test embed, and record it. The existing `db/version_check.py` already tracks embedding model version — leverage that.

3. **Per-source schedule interval**
   - What we know: INDX-04 says "configurable per source." The `Source` model has no `schedule_interval` column.
   - What's unclear: Whether to add a column to `Source` now or use a global env var for Phase 12 (with per-source granularity deferred).
   - Recommendation: Use a global `INDEX_INTERVAL_HOURS` env var for Phase 12 (applies to all sources equally). Adding a per-source column is a migration that adds complexity; Phase 12 can satisfy the requirement with a single configurable interval. Document that per-source intervals can be added in a later phase without changing the scheduler pattern.

4. **FastAPI BackgroundTasks vs APScheduler threading for manual trigger**
   - What we know: Long index runs (100k+ files) could block the event loop if not handled correctly.
   - What's unclear: Whether `BackgroundTasks` is sufficient or if `run_in_executor` is required.
   - Recommendation: Use `fastapi.BackgroundTasks` for the manual trigger endpoint — it runs the function in a thread pool automatically and returns `202 Accepted` immediately. The scheduled run already runs in APScheduler's thread pool.

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 9.0.2 |
| Config file | `backend/pyproject.toml` (`[tool.pytest.ini_options]`) |
| Quick run command | `cd backend && python -m pytest tests/indexer/ -x -q` |
| Full suite command | `cd backend && python -m pytest tests/ -q` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| INDX-01 | Full pipeline: extract → chunk → embed → upsert runs end-to-end on a text file | integration (mock embedding + memory vector DB) | `pytest tests/indexer/test_service.py::test_full_pipeline -x` | ❌ Wave 0 |
| INDX-02 | No raw text stored in SQLite Chunk or File rows | unit | `pytest tests/indexer/test_service.py::test_no_raw_content_in_db -x` | ❌ Wave 0 |
| INDX-03 | POST /api/index/run returns 202 and triggers background indexing | integration | `pytest tests/indexer/test_router.py::test_manual_trigger -x` | ❌ Wave 0 |
| INDX-04 | Scheduler job is registered with correct interval; scheduler starts/stops with app lifespan | unit (mock scheduler) | `pytest tests/indexer/test_scheduler.py -x` | ❌ Wave 0 |
| INDX-05 | Unchanged file (mtime same) is skipped; changed file (hash different) is re-indexed | unit | `pytest tests/indexer/test_service.py::test_incremental_skip -x` | ❌ Wave 0 |
| INDX-05 | Clock-drift file (mtime changed, hash same) updates mtime but does not re-embed | unit | `pytest tests/indexer/test_service.py::test_clock_drift -x` | ❌ Wave 0 |
| INDX-06 | GET /api/index/status returns per-source last_run, file_counts, errors | integration | `pytest tests/indexer/test_router.py::test_status_endpoint -x` | ❌ Wave 0 |
| SRCS-01 | LocalSourceConnector.discover() returns files from source.path | unit (tmp_path fixture) | `pytest tests/indexer/test_connector.py::test_local_discover -x` | ❌ Wave 0 |
| SRCS-03 | Source.hostname is set to socket.gethostname() after first discover() call | unit | `pytest tests/indexer/test_connector.py::test_hostname_stamped -x` | ❌ Wave 0 |

### Sampling Rate

- **Per task commit:** `cd backend && python -m pytest tests/indexer/ -x -q`
- **Per wave merge:** `cd backend && python -m pytest tests/ -q`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `backend/tests/indexer/__init__.py` — package marker
- [ ] `backend/tests/indexer/conftest.py` — shared fixtures: `db_session`, mock `EmbeddingProvider`, mock `VectorDBProvider` (memory), sample `Source` record, sample `File` record, `tmp_path` file tree
- [ ] `backend/tests/indexer/test_service.py` — covers INDX-01, INDX-02, INDX-05
- [ ] `backend/tests/indexer/test_connector.py` — covers SRCS-01, SRCS-03
- [ ] `backend/tests/indexer/test_scheduler.py` — covers INDX-04
- [ ] `backend/tests/indexer/test_router.py` — covers INDX-03, INDX-06
- [ ] New package: `uv add apscheduler "qdrant-client[fastembed]"` — apscheduler not yet in pyproject.toml; fastembed extra not yet activated

---

## Sources

### Primary (HIGH confidence)

- APScheduler 3.x official docs (apscheduler.readthedocs.io/en/3.x/userguide.html) — BackgroundScheduler API, add_job interval trigger, start/shutdown lifecycle
- Qdrant text search docs (qdrant.tech/documentation/guides/text-search/) — SparseVectorParams, Modifier.IDF, hybrid collection creation pattern
- Qdrant 1.10 release notes (qdrant.tech/blog/qdrant-1.10.x/) — built-in IDF modifier confirmed stable since 1.10
- Hugging Face Qdrant/bm25 model card (huggingface.co/Qdrant/bm25) — fastembed SparseTextEmbedding API, index/value output format
- Project codebase — `backend/app/db/models.py`, `backend/app/extraction/`, `backend/app/providers/`, `backend/app/crawl/` — confirmed existing contracts

### Secondary (MEDIUM confidence)

- APScheduler PyPI page — confirmed 3.11.x is latest stable; 4.x is pre-release
- Multiple FastAPI + APScheduler tutorial articles — consistent pattern: BackgroundScheduler + lifespan context; verified against official APScheduler 3.x docs
- fastembed GitHub (github.com/qdrant/fastembed) — SparseTextEmbedding class confirmed as the BM25 entry point

### Tertiary (LOW confidence)

- Community articles on BackgroundTasks vs run_in_executor for long-running FastAPI tasks — implementation pattern widely cited but not in official FastAPI docs for this specific scenario

---

## Metadata

**Confidence breakdown:**
- Standard stack (APScheduler 3.x, fastembed/BM25, qdrant-client): HIGH — verified via official docs and PyPI
- Architecture patterns (IndexerService, pipeline stages, LocalSourceConnector): HIGH — based on existing codebase contracts (Phase 11 ExtractionResult, Phase 10 Source model, CrawlService pattern)
- Incremental indexing (hash+mtime gate): HIGH — directly extends existing CrawlService logic already proven in production
- BM25 + IDF configuration: HIGH — Qdrant docs + STATE.md locked decision
- APScheduler version warning (avoid 4.x): HIGH — explicitly documented by maintainer
- Per-source schedule granularity: MEDIUM — requirement says "configurable per source"; global env var satisfies the requirement at Phase 12 scope; per-row column is a future enhancement

**Research date:** 2026-03-12
**Valid until:** 2026-04-12 (APScheduler 3.x and qdrant-client 1.x are stable; fastembed model API is stable)
