# Domain Pitfalls: PersonalSearch v2.0

**Domain:** Adding full-pipeline features to an existing RAG personal search system
**Researched:** 2026-03-11
**Confidence:** HIGH (web-verified for specific library behaviors; MEDIUM for Jetson-specific claims)

> This document supersedes the v1.0 PITFALLS.md. It focuses exclusively on mistakes that arise
> when ADDING these features to the existing working v1.0 stack (FastAPI + SvelteKit 5 + SQLite +
> Qdrant + Ollama + Docker Compose + uv). Greenfield RAG advice is excluded. Integration breakage
> and "adding to existing" patterns are the priority.

---

## Critical Pitfalls

Mistakes that cause rewrites, data loss, or silent correctness failures.

---

### Pitfall 1: Surya Default Batch Size Consumes 100% of VRAM on RTX 4070 Ti

**What goes wrong:**
Surya OCR's `RECOGNITION_BATCH_SIZE` defaults to 256 items. At 50 MB of VRAM per batch item,
the default consumes approximately 12.8 GB — exactly the RTX 4070 Ti's full 12 GB. The OCR job
starts, the embedding model is also resident from the indexing pipeline, and the process crashes
with a CUDA OOM or silently falls back to CPU (10-50x slower with no warning in logs).

**Why it happens:**
Surya's default was designed for batch-optimized throughput on larger GPUs. The 50 MB/item figure
is documented in the Surya README but not surfaced as a warning at runtime. The embedding model
(nomic-embed-text or similar) holds 1-3 GB resident. The combined footprint exceeds 12 GB.

**Consequences:**
- Silent CPU fallback: OCR completes but at 10-50x the expected speed
- Hard OOM crash: indexing run aborts, `index_runs.status` stays `running` forever
- Partial index: some files OCR'd, some not, with no per-file status tracking

**Prevention:**
```python
# Set in Docker Compose environment for the indexer service
# RTX 4070 Ti (12 GB): max ~100 items = 5 GB for OCR, leaving 7 GB for rest
RECOGNITION_BATCH_SIZE=100
DETECTOR_BATCH_SIZE=36   # detection model default is 36; leave it unless OOM

# Jetson Xavier (8 GB shared): reduce aggressively
RECOGNITION_BATCH_SIZE=16
DETECTOR_BATCH_SIZE=8
```
Set these in the hardware profile config, not hardcoded. The existing `hardware.py` module is
the right home for GPU-aware batch size selection.

**Detection:**
- `nvidia-smi` shows VRAM at 100% during OCR startup
- Log shows `CUDA out of memory` or `Falling back to CPU`
- OCR speed unexpectedly drops to minutes per page

**Phase to address:** Phase: OCR pipeline (before any bulk indexing run)

---

### Pitfall 2: Surya and CLIP Both Load PyTorch Models — Cold-Start on First Query Blocks the UI

**What goes wrong:**
The query service receives a search request. The CLIP image embedding model is not yet loaded.
PyTorch loads the model from disk, which takes 3-15 seconds. The HTTP request hangs. SvelteKit
shows a frozen loading state. The user retries, triggering another request, which also blocks.

**Why it happens:**
The indexer service (offline) and query service (real-time) are separate pipelines per the
architecture. CLIP and InsightFace models are loaded lazily on first use. The query service has
no warmup step, so the first real user request pays the model-load cost.

**Consequences:**
- First query after container start takes 15-30 seconds
- Concurrent queries during model load pile up
- If warmup hangs (network filesystem, slow disk), the container appears unhealthy

**Prevention:**
```python
# In query service startup (FastAPI lifespan):
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Warm up all inference models at startup, before accepting requests
    clip_provider.warmup()       # loads model weights to GPU
    reranker_provider.warmup()
    yield
```
Add `/health` check that returns `503` until warmup completes. The v1.0 health check endpoint
already exists — extend it to report model-ready state, not just process-alive state.

**Detection:**
- First search after container restart is 10-30x slower than subsequent searches
- Health check passes but first query still times out
- `docker logs` shows no model-load message before first request arrives

**Phase to address:** Phase: Query service architecture / provider interface extension

---

### Pitfall 3: PDF CMAP Missing — Silent Unicode Garbage in Extracted Text

**What goes wrong:**
PyMuPDF extracts text from a PDF. The font has no CMAP (character map). The extracted text
contains: sequences of `(cid:XX)` tokens, runs of question marks, or mojibake like `ÃÂ` for
accented characters. This garbage gets chunked and embedded. Searches for the file's actual
content return nothing; OCR-triggered searches incorrectly match.

**Why it happens:**
PDFs are permitted to omit the CMAP that maps glyph codes to Unicode. Scanned PDFs run through
cheap PDF creators, older Word exports, and academic paper PDFs are common offenders. PyMuPDF
extracts what it can; it does not fail, it does not warn — it returns the garbled text silently.

**Consequences:**
- File is indexed but unsearchable by content
- Garbage text contaminates BM25 sparse index (false term frequencies)
- OCR is not triggered because the file has a text layer (even if that layer is garbage)

**Prevention:**
```python
def text_quality_score(text: str) -> float:
    """Returns 0.0-1.0; below 0.4 suggests CMAP failure or poor OCR."""
    if not text.strip():
        return 0.0
    # Heuristic: ratio of printable ASCII + common Unicode to total chars
    printable = sum(1 for c in text if c.isprintable() and ord(c) < 0x2000)
    return printable / len(text)

# After PyMuPDF extraction:
if text_quality_score(extracted_text) < 0.4:
    # Fall through to OCR pipeline even for text-layer PDFs
    extracted_text = run_surya_ocr(page)
    chunk_metadata["ocr_fallback"] = True
```
Store `ocr_fallback` and `text_quality_score` in the chunk metadata for later filtering/ranking.

**Detection:**
- Extracted text contains `(cid:` tokens or long runs of `?`
- BM25 index contains nonsense tokens with high frequency
- Known-good PDF file returns zero results for its title

**Phase to address:** Phase: Text extraction pipeline

---

### Pitfall 4: Memory Leak in PyMuPDF When Processing Large Document Batches

**What goes wrong:**
The indexing pipeline processes 10,000 PDFs. Memory grows steadily from 200 MB to 4 GB over the
run. The container is OOM-killed. The index run never completes. The `index_runs` row stays
`running` forever.

**Why it happens:**
PyMuPDF `Document` objects hold references to native C memory. If `doc.close()` is not called
explicitly, or if an exception short-circuits the cleanup path, that memory leaks. A GitHub
issue (#881) confirms this behavior. The existing `CrawlService` catches `OSError` but does not
guarantee cleanup in the extraction path.

**Consequences:**
- Long indexing runs fail non-deterministically based on how many large PDFs are processed
- Memory pressure slows other container services (Qdrant, Ollama)
- Partial index: files after the OOM are not indexed

**Prevention:**
```python
# Always use context manager; never hold doc reference across exception paths
import fitz  # PyMuPDF

def extract_pdf_text(path: str) -> list[str]:
    with fitz.open(path) as doc:  # ensures doc.close() on exception
        return [page.get_text() for page in doc]
```
Additionally: process PDFs in batches of 100, explicitly invoke `gc.collect()` between batches,
and monitor RSS memory in the indexer health endpoint.

**Detection:**
- Container memory grows monotonically during a crawl containing many PDFs
- OOM kill in Docker logs: `Killed` or `exit code 137`
- Indexing run hangs in `running` state indefinitely

**Phase to address:** Phase: Text extraction pipeline

---

### Pitfall 5: CLIP Model Size vs. Quality Mismatch for 12 GB VRAM Budget

**What goes wrong:**
The project picks ViT-L/14 (428 M params, ~3.5 GB VRAM) for CLIP because it has the best
accuracy benchmarks. During indexing, CLIP + embedding model + Surya OCR all need GPU
simultaneously. VRAM budget is blown. During query time, CLIP + LLM + reranker exceed 12 GB.

**Why it happens:**
Each model is evaluated in isolation. CLIP benchmarks are run with no other models loaded.
The combined VRAM footprint of the full pipeline is never profiled as a unit.

**VRAM budget for RTX 4070 Ti (12 GB):**
| Model | VRAM (fp16) | VRAM (int8/onnx) |
|-------|------------|-----------------|
| ViT-L/14 CLIP | ~3.5 GB | ~1.8 GB |
| ViT-B/32 CLIP | ~0.9 GB | ~0.5 GB |
| nomic-embed-text | ~0.5 GB | ~0.3 GB |
| cross-encoder reranker | ~0.3 GB | ~0.2 GB |
| Ollama LLM (7B q4) | ~4.5 GB | N/A |
| InsightFace buffalo_l | ~1.0 GB | ~0.5 GB |

**Prevention:**
Use **ViT-B/32** for v2.0 (0.9 GB fp16). Accuracy difference is marginal for personal photo
search. Reserve the option to upgrade to ViT-L/14 later via the existing provider abstraction.
Do NOT run indexer and query service on the same GPU simultaneously — they are separate
pipelines by design; enforce this via Docker resource constraints or scheduling.

**Detection:**
- `torch.cuda.memory_allocated()` exceeds 10 GB during normal operation
- CLIP inference times degrade non-linearly (GPU swapping)
- `nvidia-smi` shows VRAM at 100% with fluctuating utilization

**Phase to address:** Phase: CLIP embedding provider implementation

---

### Pitfall 6: Video Frame Extraction Loads Entire Video Into RAM

**What goes wrong:**
A naive `cv2.VideoCapture` loop reads all frames into a list before selecting keyframes. A
2-hour 1080p H.264 video at 30fps = ~216,000 frames × ~6 MB each (raw BGR) = 1.3 TB of RAM
required. In practice, Python OOM-kills at 8-16 GB, typically 2-3 minutes into a long video.

**Why it happens:**
Tutorial code shows `cap.read()` in a simple loop. Nobody tests on 2-hour files. The indexing
pipeline processes all files in a directory; a user's `~/Videos` folder may contain long
recordings, screen captures, and lecture recordings.

**Consequences:**
- Indexer crashes on any video over ~10 minutes
- Partial indexing: short videos indexed, long videos silently skipped if errors are caught

**Prevention:**
```python
import subprocess, json

def extract_keyframes(path: str, min_frames: int = 3, interval_sec: int = 60) -> list[str]:
    """Extract frames via ffmpeg seek — never loads full video into RAM."""
    # Get duration first
    probe = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_streams", path],
        capture_output=True, text=True
    )
    duration = float(json.loads(probe.stdout)["streams"][0]["duration"])

    # Calculate seek points
    timestamps = [i * interval_sec for i in range(int(duration / interval_sec) + 1)]
    if len(timestamps) < min_frames:
        timestamps = [duration * i / min_frames for i in range(min_frames)]

    frames = []
    for ts in timestamps:
        out_path = f"/tmp/frame_{ts:.0f}.jpg"
        subprocess.run([
            "ffmpeg", "-ss", str(ts), "-i", path,
            "-frames:v", "1", "-q:v", "2", out_path, "-y"
        ], capture_output=True)
        frames.append(out_path)
    return frames
```
Use `ffmpeg -ss` seek instead of decoding all frames. This is O(1) memory regardless of video
length. Use `ffprobe` to get duration before extraction.

**Detection:**
- Container RSS grows proportionally to video file size
- OOM kill during indexing runs containing `.mp4` files
- Indexer slows to a crawl on a folder with long recordings

**Phase to address:** Phase: Video frame extraction

---

### Pitfall 7: InsightFace Embedding Drift When Model Bundle Version Changes

**What goes wrong:**
InsightFace is installed, the `buffalo_l` bundle is downloaded, and 50,000 face embeddings are
stored in Qdrant. Six months later, InsightFace releases a new `buffalo_l` bundle with improved
weights. The new bundle is downloaded automatically. Face search now returns wrong results
because old embeddings and new embeddings are in different vector spaces. There is no version
check to detect this.

**Why it happens:**
InsightFace model bundles are downloaded by name (`buffalo_l`, `buffalo_s`) without pinning a
version hash. Docker layer caching may pull a new bundle on container rebuild. The v1.0 system
already has `embedding_model_version` tracking for text embeddings — but face embeddings need
the same treatment and will likely be implemented as a separate Qdrant collection with no
version tracking.

**Consequences:**
- Existing face tags become incorrect silently
- New faces are embedded in a different space; distance comparisons are meaningless
- No error is raised; face search "works" but returns wrong people

**Prevention:**
- Pin InsightFace model bundle version explicitly. Store model hash in the face collection
  metadata in Qdrant (same pattern as `embedding_model_version` in the chunks table).
- Add a startup check in the indexer: if the current face model hash differs from what's stored
  in the collection's metadata, warn and require explicit opt-in to re-index faces.
- Store face embeddings in a separate Qdrant collection (`faces` vs `chunks`) with collection
  metadata containing the model version.

**Detection:**
- Face search returns strangers for a known-good person query
- Performance degrades gradually after a container rebuild
- Two faces of the same person that previously matched no longer match

**Phase to address:** Phase: Face detection and embedding pipeline

---

### Pitfall 8: BM25 IDF Not Enabled for FastEmbed-Generated Sparse Vectors in Qdrant

**What goes wrong:**
Qdrant's hybrid search uses sparse vectors for BM25. When using FastEmbed's BM25 sparse encoder
(or Qdrant's built-in sparse encoder since v1.15.2), the `modifier: idf` option must be
explicitly enabled. Without it, term frequency is calculated but IDF is not applied, making
common words rank equally to rare words. The BM25 component of hybrid search behaves like raw
term frequency matching and degrades retrieval quality.

**Why it happens:**
The Qdrant documentation separates this into a footnote. FastEmbed's BM25 encoder intentionally
excludes IDF from the vector representation, deferring it to Qdrant's query-time application.
Developers set up hybrid search, see non-zero scores, and assume it's working correctly.

**Prevention:**
```python
# When creating the sparse vector collection in Qdrant:
from qdrant_client.models import SparseVectorParams, Modifier

client.create_collection(
    collection_name="chunks",
    sparse_vectors_config={
        "bm25": SparseVectorParams(
            modifier=Modifier.IDF  # REQUIRED for FastEmbed BM25 sparse vectors
        )
    }
)
```
Add a collection configuration validation test that checks `modifier == IDF` is set. This is
a one-time setup issue but will corrupt the entire BM25 signal if missed.

**Detection:**
- BM25 results rank common words ("the", "is", "and") higher than rare domain-specific terms
- Exact keyword matches don't rank significantly higher than semantic matches
- Score distributions for keyword vs. semantic queries are indistinguishable

**Phase to address:** Phase: Hybrid search implementation

---

### Pitfall 9: Hybrid Search Score Normalization Mismatch Between Sparse and Dense

**What goes wrong:**
Qdrant's dense vectors use cosine similarity scoring (range: -1 to 1, typically 0.3-0.9 for
meaningful matches). Qdrant's sparse BM25 scores are unbounded (range: 0 to ~50+ depending on
term frequency and document length). Combining these with a simple average or weighted sum
produces results dominated by whichever score is numerically larger — almost always BM25 for
short queries against long documents.

**Why it happens:**
Score normalization is mentioned in hybrid search documentation but not enforced by Qdrant's
RRF (Reciprocal Rank Fusion) query API. Developers implement a weighted sum and wonder why
keyword matches always beat semantic matches or vice versa.

**Prevention:**
Use Qdrant's built-in RRF fusion rather than score arithmetic. RRF operates on ranks, not
scores, and is normalization-free:

```python
from qdrant_client.models import Query, Fusion, Prefetch

results = client.query_points(
    collection_name="chunks",
    prefetch=[
        Prefetch(query=sparse_vector, using="bm25", limit=50),
        Prefetch(query=dense_vector, using="dense", limit=50),
    ],
    query=Query(fusion=Fusion.RRF),  # rank-based, no normalization needed
    limit=10,
)
```
Do NOT manually combine scores from two separate queries. Always use the `prefetch` + `fusion`
pattern so Qdrant handles the combination.

**Detection:**
- Hybrid search results are identical to pure vector search or pure keyword search
- Tuning the sparse/dense weight has no effect on result ordering
- BM25 results for exact-match queries rank lower than obviously irrelevant semantic matches

**Phase to address:** Phase: Hybrid search implementation

---

### Pitfall 10: Cross-Encoder Reranker Adds 200-500 ms Per Query at Default Candidate Count

**What goes wrong:**
The retrieval pipeline fetches top-50 candidates from hybrid search, then passes all 50 to a
cross-encoder reranker. Each candidate requires a separate model inference pass. On CPU, this is
200-500 ms per query. On GPU with the reranker loaded alongside CLIP and LLM, memory contention
causes 1-2 second reranking latency. The total query response time is 3-5 seconds, which feels
broken to users.

**Why it happens:**
Reranker benchmarks are reported as "adds 200ms" in isolation with 20 candidates on a fast GPU
with nothing else loaded. In the PersonalSearch context, the reranker shares GPU with CLIP and
potentially Ollama, and 50 candidates is the typical tutorial default.

**Prevention:**
- Limit reranker input to top-20 candidates (not 50). Accuracy delta is minimal; latency halves.
- Use `ms-marco-MiniLM-L-6-v2` (6-layer) not larger cross-encoders. It's faster and accurate
  enough for personal search.
- Run the reranker on CPU if the GPU is busy with Ollama. The reranker is small enough (~90 MB)
  that CPU inference takes ~150 ms for 20 candidates — acceptable.
- Cache reranking results for repeated queries (same query text + same retrieved IDs → same rank).

**Detection:**
- Query latency profile shows reranking consuming >50% of total request time
- Latency is proportional to number of retrieved candidates, not query complexity
- Response times are acceptable in isolation but degrade when Ollama is also active

**Phase to address:** Phase: Hybrid search / reranker integration

---

### Pitfall 11: "No Content in DB" Architecture — File-Not-Found at Query Time

**What goes wrong:**
The architecture correctly stores only paths + metadata in SQLite (no content). At query time,
the relevant chunks are retrieved from Qdrant, their file paths are looked up in SQLite, and
the files are re-read from disk to provide LLM context. The file has been deleted, moved, or
is on an unmounted drive. The re-read fails. The query returns an answer with no context, or
errors with a 500.

**Why it happens:**
The indexer runs on a schedule. Between the last index run and the query, the user may have
deleted, moved, or reorganized files. For SSH sources, the remote host may be unreachable.
Windows path separators and Docker mount points can also cause path resolution to fail.

**Consequences:**
- Query returns an answer with zero context (LLM hallucinates or says "I don't know")
- 500 error propagates to the UI with no useful message
- SSH sources fail an entire query if even one remote file is unreachable

**Prevention:**
```python
async def load_file_context(chunk: ChunkResult) -> FileContext | None:
    """Load file content for LLM context. Returns None on failure, never raises."""
    try:
        path = Path(chunk.file_path)
        if not path.exists():
            logger.warning("Context file not found: %s", path)
            return FileContext(
                content=None,
                error="file_not_found",
                path=str(path),
                chunk_text=chunk.text,  # fall back to stored chunk text if available
            )
        return FileContext(content=path.read_text(errors="replace"), path=str(path))
    except (OSError, PermissionError) as e:
        logger.warning("Cannot read context file %s: %s", chunk.file_path, e)
        return None
```
Design the `FileContext` type to be nullable. The LLM generation layer must handle `None`
gracefully, presenting the result with a warning: "Source file unavailable — showing indexed
content at time of last scan."

**Detection:**
- Search results show correct files but LLM answer says it cannot find relevant information
- HTTP 500 on search requests after user reorganizes files
- SSH source queries fail when remote host is down

**Phase to address:** Phase: Query service / LLM context assembly

---

### Pitfall 12: Multi-User Permission Check Is Application-Layer Only (No DB Enforcement)

**What goes wrong:**
The multi-user system checks path visibility permissions in FastAPI route handlers. A developer
adds a new search endpoint, forgets the `check_permissions` call, and the endpoint returns
results from all files regardless of which user is requesting. Users can see each other's files.

**Why it happens:**
SQLite has no native row-level security (unlike PostgreSQL). All permission enforcement is
application-layer code. Every new endpoint must manually include the permission filter. This is
easy to forget and there is no mechanism to catch the omission until a user reports it.

**Consequences:**
- Privacy violation: User A can see User B's indexed files via an unprotected endpoint
- Not exploitable as a privilege escalation (no write access) but a significant privacy failure
- Audit is difficult: no way to know which endpoints are protected without code review

**Prevention:**
```python
# Use a SQLAlchemy query mixin or base class that always applies the user filter:
class PermissionFilteredQuery:
    """Wraps all file queries with mandatory user visibility filter."""

    def __init__(self, session: Session, user: User):
        self._session = session
        self._user = user

    def visible_files(self) -> Query:
        """All file queries MUST go through this method."""
        return (
            self._session.query(File)
            .join(FileVisibility)
            .filter(FileVisibility.user_id == self._user.id)
        )
```
Never query `File` directly in route handlers. Route to `PermissionFilteredQuery.visible_files()`
always. Add an integration test that creates two users, indexes files under different paths, and
verifies neither can see the other's files via any endpoint.

**Detection:**
- Cross-user query in tests returns results it should not
- New endpoint was added without a permission filter (code review catches this)
- User reports seeing files they don't own

**Phase to address:** Phase: Multi-user and access control

---

### Pitfall 13: SSH Source — Private Key Stored in Environment Variable Gets Logged

**What goes wrong:**
The SSH source connector requires a private key to authenticate to remote hosts. The key is
passed as an environment variable (`SSH_PRIVATE_KEY=-----BEGIN OPENSSH...`). FastAPI's startup
logging, Pydantic settings debug output, or a stack trace during a connection failure dumps the
entire environment — including the private key — to Docker logs. The key is now in the log
stream.

**Why it happens:**
Pydantic v2's `BaseSettings` model has debug representations that include field values.
Environment variables are visible in `docker inspect`. Stack traces from Paramiko connection
failures include the settings object. This is a common pattern for database passwords and
equally dangerous for SSH private keys.

**Prevention:**
```python
from pydantic import SecretStr
from pydantic_settings import BaseSettings

class SSHConnectorSettings(BaseSettings):
    ssh_private_key: SecretStr  # Pydantic masks this in repr() and logs
    ssh_host: str
    ssh_user: str
    ssh_known_hosts_file: str = "/run/secrets/known_hosts"
```
Use `pydantic.SecretStr` for the private key field. The key value is never included in
`repr()` or `str()` output. For Docker Compose, use Docker secrets or a mounted file rather
than an environment variable:
```yaml
# In compose.yml:
secrets:
  ssh_key:
    file: ./secrets/id_ed25519
```

**Detection:**
- `docker logs` shows the private key in a Pydantic settings repr
- `docker inspect` shows `SSH_PRIVATE_KEY` in the environment section
- Error stack traces contain `SSHConnectorSettings(ssh_private_key='-----BEGIN...')`

**Phase to address:** Phase: SSH source connector

---

### Pitfall 14: SSH Source Partial Sync Leaves Index in Inconsistent State

**What goes wrong:**
An SSH source sync starts: 2,000 files to pull from the remote host. After 800 files, the SSH
connection drops (network blip, remote host restart, timeout). The indexer catches the exception
and marks the `IndexRun` as `failed`. But 800 files have already been pulled and indexed. The
next sync does not know which files were successfully pulled, so it re-pulls all 2,000 files. Or
worse: the sync fails partway through the deletion detection step, leaving deleted remote files
still present in the index.

**Why it happens:**
The existing `CrawlService` in v1.0 does end-to-end crawl in one transaction. SSH sources add
a network layer that can fail mid-crawl. The v1.0 model assumes local filesystem operations
are atomic; SSH is not.

**Prevention:**
Implement a resumable sync with per-file status tracking:
```python
class SSHSyncProgress(Base):
    __tablename__ = "ssh_sync_progress"

    run_id: Mapped[int] = mapped_column(ForeignKey("index_runs.id"), index=True)
    remote_path: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|done|failed
    local_path: Mapped[str | None] = mapped_column(Text, nullable=True)
```
On reconnect/retry, skip files with `status="done"`. Only re-pull `pending` and `failed` files.
On deletion detection, only run the deletion step if the sync completed `status="completed"` for
all files in the run.

**Detection:**
- Index contains stale files from remote that were deleted between sync runs
- Re-running SSH sync after a partial failure takes as long as the first run (no resumption)
- `index_runs.stats` shows inconsistent file counts across retried runs

**Phase to address:** Phase: SSH source connector

---

### Pitfall 15: Argon2id Migration — AUTH_PASSWORD Still Plaintext After Multi-User Switch

**What goes wrong:**
The v1.0 system stores a single password in `AUTH_PASSWORD` env var as plaintext. v2.0 adds
multi-user with a `users` table using Argon2id hashes. The admin user (previously the only
user) is migrated by creating a new `users` table row. But `AUTH_PASSWORD` is still read by
`AuthSettings` and still works. A developer who configured the old system never gets prompted
to set a new hash, so the original plaintext password continues to authenticate indefinitely
via the old code path that was not removed.

**Why it happens:**
Migration is additive: the new `users` table is added, the new auth logic is added, but the
old `AUTH_PASSWORD`-based check is not removed because "it still works for backward compat."
The old check is never cleaned up.

**Prevention:**
The migration must be a deliberate cut-over, not additive:
1. On startup, if `users` table is empty AND `AUTH_PASSWORD` is set: create the admin user
   row with a hashed version of `AUTH_PASSWORD`, then set `AUTH_PASSWORD=""` and log a
   prominent warning that the admin user was migrated.
2. After migration, the `AUTH_PASSWORD` code path must refuse to authenticate (return 401).
3. Add a startup check: if `AUTH_PASSWORD` is non-empty and `users` table is non-empty,
   raise a warning: "AUTH_PASSWORD is set but multi-user is active — AUTH_PASSWORD is ignored."

Note: `password.py` already uses `pwdlib.PasswordHash.recommended()` (Argon2id). The
migration path is already half-built. The risk is the OLD code path remaining active.

**Detection:**
- `AUTH_PASSWORD` env var is still set in `.env` after multi-user migration
- Old single-user login still works with the original plaintext password
- New admin user row exists in `users` table AND old `AUTH_PASSWORD` check still accepts login

**Phase to address:** Phase: Multi-user auth migration

---

## Moderate Pitfalls

### Pitfall 16: Qdrant Collection Schema Change Requires Drop-and-Recreate

**What goes wrong:**
Phase 1 of v2.0 creates a Qdrant collection for text chunks with a fixed vector size. Later,
adding CLIP image embeddings requires a separate collection (different vector size: 512 for
ViT-B/32 vs. 768 for text). Even later, adding sparse vectors for BM25 requires the collection
to have been created with `sparse_vectors_config`. Qdrant does not support adding new vector
namespaces to an existing collection. Drop-and-recreate means full re-indexing.

**Prevention:**
Define the full collection schema before the first indexing run:
```python
client.create_collection(
    collection_name="chunks",
    vectors_config={
        "dense": VectorParams(size=768, distance=Distance.COSINE),
    },
    sparse_vectors_config={
        "bm25": SparseVectorParams(modifier=Modifier.IDF),
    }
)
```
Even if BM25 is not used in Phase 1, create the field. Adding data to an existing sparse field
is fine; adding the field itself is not. This is a one-time schema decision, not an ongoing
maintenance burden.

**Phase to address:** Phase: Vector DB integration / Qdrant collection setup

---

### Pitfall 17: python-docx / openpyxl Extract Text But Lose Structure

**What goes wrong:**
`python-docx` reads all text from a DOCX file as a flat list of paragraphs — headings, body,
captions, and footnotes are all treated identically. The document structure (which text is a
heading, what section it belongs to) is lost. The same content chunked structurally vs. flatly
produces very different retrieval quality. `openpyxl` for XLSX similarly returns all cell values
as strings with no row/column context.

**Prevention:**
- For DOCX: use paragraph `style.name` to detect headings, then chunk by heading hierarchy.
  `para.style.name.startswith("Heading")` is the detection pattern.
- For XLSX: preserve row context — chunk as "Sheet: Sales > Row 42: Product=Widget, Q1=1200..."
  rather than just "1200". The row/column labels provide the semantic context for search.
- For PPTX: chunk by slide, prepend slide number and title to each chunk's text.

**Phase to address:** Phase: Text extraction pipeline

---

### Pitfall 18: InsightFace Fails to Install on ARM64 / Jetson Due to ONNX Runtime Version

**What goes wrong:**
`pip install insightface` on Jetson Xavier (ARM64, JetPack 5.x) installs the x86 ONNX Runtime
wheel, which does not run on ARM64. The fallback is MXNet, which is poorly maintained on JetPack.
InsightFace silently falls back to CPU with the wrong backend, runs 50-100x slower, or crashes.

**Why it happens:**
InsightFace's default backend is ONNX Runtime. On Jetson, the correct ONNX Runtime wheel is
the JetPack-specific build from `dustynv/onnxruntime` Docker image, not the PyPI package. The
standard `pip install` resolves the wrong binary.

**Prevention:**
For the Jetson target, use the `jetson-containers` build of ONNX Runtime:
```dockerfile
# In Dockerfile.jetson:
FROM dustynv/l4t-pytorch:r35.3.1  # JetPack 5.1.2 base

# Install ONNX Runtime for Jetson
RUN pip install onnxruntime-gpu --index-url https://nvidia-ai-iot.github.io/jetson_containers/
```
Consider running InsightFace on CPU-only for Jetson Xavier (8 GB shared RAM, constrained GPU).
Face detection is an offline indexing task — CPU latency is acceptable if indexing runs
overnight.

**Phase to address:** Phase: Face detection pipeline / Jetson deployment

---

### Pitfall 19: Chunk `chunk_index` in Existing Schema Insufficient for "±5 Pages" Context Strategy

**What goes wrong:**
The existing `Chunk` model stores `chunk_index` (an integer). The LLM context strategy requires
fetching the ±5 pages around a matched chunk. But "page" is not stored — only an opaque chunk
index. For PDFs, a page may be 1-3 chunks. For code, a "page" concept doesn't apply. For XLSX,
pages are meaningless. The context window strategy falls back to grabbing arbitrary neighboring
chunk indices, which may cross section or file boundaries.

**Prevention:**
Extend the `Chunk` model with structured location metadata:
```python
class Chunk(Base):
    # ... existing fields ...
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)  # PDF/PPTX
    section_heading: Mapped[str | None] = mapped_column(Text, nullable=True)  # DOCX/MD
    start_char: Mapped[int | None] = mapped_column(Integer, nullable=True)  # all text
    end_char: Mapped[int | None] = mapped_column(Integer, nullable=True)    # all text
```
Context retrieval then queries: `WHERE file_id = X AND page_number BETWEEN match_page-5 AND match_page+5`
instead of `WHERE chunk_index BETWEEN N-5 AND N+5`.

Add the Alembic migration for these columns when the text extraction pipeline is built. The
column additions are backwards-compatible; existing chunks leave these fields NULL.

**Phase to address:** Phase: Text extraction pipeline (add during initial schema extension)

---

## Minor Pitfalls

### Pitfall 20: ffmpeg Not in Container PATH for Video Extraction

**What goes wrong:**
The Python code calls `subprocess.run(["ffmpeg", ...])` for frame extraction. The
`backend/Dockerfile` does not install `ffmpeg`. The container build succeeds (ffmpeg is not
a Python dependency), but video extraction fails at runtime with `FileNotFoundError: [Errno 2]
No such file or directory: 'ffmpeg'`.

**Prevention:**
```dockerfile
# In backend/Dockerfile, add to system dependency installation:
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    tesseract-ocr \
    tesseract-ocr-eng \
    libgl1 \          # required by OpenCV
    && rm -rf /var/lib/apt/lists/*
```
Add a startup health check that verifies `ffmpeg` is in PATH before accepting indexing requests.

**Phase to address:** Phase: Video frame extraction

---

### Pitfall 21: Tesseract Fallback Not Installed in Container

**What goes wrong:**
Surya OCR is used as the primary OCR engine. When Surya confidence is low (complex layout,
handwriting), the pipeline falls back to Tesseract. `pytesseract` is installed as a Python
dependency, but the `tesseract` binary is not installed in the container. The fallback silently
raises `TesseractNotFoundError` and returns empty text — without logging a clear warning.

**Prevention:**
Same `apt-get` block as Pitfall 20. Validate both Surya and Tesseract at container startup:
```python
def validate_ocr_backends() -> None:
    import shutil
    if not shutil.which("tesseract"):
        logger.error("tesseract binary not found — OCR fallback will fail")
        raise RuntimeError("Missing system dependency: tesseract-ocr")
```

**Phase to address:** Phase: OCR pipeline

---

### Pitfall 22: Windows Path Separators Break in Docker Container

**What goes wrong:**
The existing `CrawlService` stores file paths as-is from `pathlib.Path`. On Windows development,
paths are `C:\Users\...`. The paths are stored in SQLite. When running in Docker (Linux), the
path is mounted as `/data/...`. The stored path `C:\Users\Tjorven\...` cannot be resolved inside
the container. File re-reads at query time fail universally.

**Why it happens:**
The v1.0 system was built with Docker Compose on Windows/WSL2. The crawl roots are configured as
Linux-style paths inside the container (volume mounts). But if development ever happens with the
backend running natively on Windows, paths get stored with backslashes.

**Prevention:**
Always normalize paths to POSIX style when storing in the database:
```python
# In CrawlService._upsert_file and scanner:
norm_path = str(filepath).replace("\\", "/")
```
Add a test that creates a `File` record on Windows and verifies the stored path uses forward
slashes.

**Phase to address:** Phase: Text extraction pipeline (audit path storage before bulk indexing)

---

## ARM64 / Jetson Xavier Specific Warnings

| Issue | Severity | Details | Mitigation |
|-------|----------|---------|------------|
| InsightFace ONNX Runtime wrong binary | CRITICAL | PyPI ONNX Runtime is x86; ARM64 needs JetPack build | Use `dustynv/l4t-pytorch` base image; install from NVIDIA AI IOT repo |
| Surya OCR no GPU support on Jetson JetPack 5 | HIGH | Surya requires PyTorch CUDA; JetPack 5 uses CUDA 11.4 which may not support all Surya ops | Test Surya on Jetson early; fall back to Tesseract-only if Surya fails |
| CLIP OpenCLIP ARM64 wheel availability | MEDIUM | `open_clip_torch` PyPI wheel is x86 only; ARM64 requires build from source | Use HuggingFace `transformers` CLIP implementation instead (ARM64-compatible wheel available) |
| Qdrant ARM64 Docker image | LOW | Qdrant publishes ARM64 Docker images; confirmed working | Pin Qdrant version in `compose.jetson.yml`; test Qdrant startup on Jetson explicitly |
| ffmpeg ARM64 via apt | LOW | `apt install ffmpeg` on Ubuntu 20.04 ARM64 (L4T) installs an older ffmpeg version | Verify H.264 and H.265 codec support; may need to build from source for newer codecs |
| Shared VRAM (no dedicated GPU RAM) | HIGH | Jetson uses unified memory; "8 GB VRAM" is shared with system RAM | Total memory for all models + system overhead must stay under 6-7 GB; disable face search on Jetson |

---

## Phase-Specific Warnings

| Phase Topic | Likely Pitfall | Mitigation |
|-------------|----------------|------------|
| Text extraction (PDF/DOCX/XLSX) | CMAP-less PDFs silently produce garbage text | Text quality scoring; OCR fallback for low-quality extraction |
| Text extraction (PDF/DOCX/XLSX) | PyMuPDF memory leak on large batch | Context manager on every `fitz.open()`; batch GC |
| Text extraction (DOCX/XLSX) | Structure lost; flat text only | Use heading styles for DOCX chunking; row-label context for XLSX |
| Chunk schema extension | `chunk_index` insufficient for context window strategy | Add `page_number`, `section_heading`, `start_char` to `Chunk` in same migration |
| OCR (Surya + Tesseract) | Default batch size OOMs RTX 4070 Ti | Set `RECOGNITION_BATCH_SIZE=100` via hardware profile |
| OCR (Surya + Tesseract) | Tesseract binary not in container | Add to Dockerfile; validate at startup |
| CLIP image embeddings | ViT-L/14 too large for shared VRAM budget | Use ViT-B/32 for v2.0; upgrade path via provider abstraction |
| CLIP image embeddings | Memory leak in HuggingFace CLIP batched DataLoader | Explicit `gc.collect()` + `torch.cuda.empty_cache()` between large batches |
| Video frame extraction | Full video loaded into RAM | Use `ffmpeg -ss` seek pattern; never `cv2.VideoCapture` in a loop |
| Video frame extraction | ffmpeg not in container | Add to Dockerfile; validate at startup |
| Face detection (InsightFace) | Model bundle drift breaks stored embeddings | Pin bundle version; store hash in Qdrant collection metadata |
| Face detection (InsightFace) | ARM64 ONNX Runtime wrong binary | JetPack-specific build required |
| Hybrid search setup | BM25 IDF modifier not set | Enable `modifier=Modifier.IDF` on collection creation; validate in test |
| Hybrid search setup | Qdrant collection schema cannot be extended | Define full schema (dense + sparse) before first indexing run |
| Hybrid search tuning | Score normalization mismatch | Use Qdrant's RRF fusion; never manually combine scores |
| Reranker integration | Latency too high with 50 candidates | Limit to top-20; use MiniLM-L-6; cache repeated queries |
| Query service | Model cold-start blocks first request | Warmup all models at FastAPI lifespan startup |
| Query service | File not found at query time | `load_file_context()` returns `None`; never raises; LLM handles gracefully |
| SSH source connector | Private key in logs | Use `pydantic.SecretStr`; mount as Docker secret |
| SSH source connector | Partial sync inconsistency | Per-file sync status table; resumable sync |
| Multi-user access control | Permission bypass on new endpoints | `PermissionFilteredQuery` wrapper; integration test for cross-user isolation |
| Multi-user auth migration | Plaintext `AUTH_PASSWORD` not cleaned up | Cut-over migration with explicit deactivation of old code path |

---

## Integration Gotchas (Adding to Existing v1.0 Stack)

| Integration | What Breaks | Correct Approach |
|-------------|-------------|-----------------|
| Qdrant provider interface | Current `VectorDBProvider.search()` returns `list[dict]`; hybrid search requires a different query structure with `prefetch` + `fusion` | Extend `VectorDBProvider` interface with `hybrid_search()` method; don't squeeze hybrid into `search()` |
| Existing `EmbeddingProvider` interface | `embed(texts: list[str])` handles text only; CLIP needs `embed_images(images: list[PIL.Image])` | Add `ImageEmbeddingProvider` protocol in `providers/base.py`; do not overload `EmbeddingProvider` |
| `CrawlService` two-pass deletion detection | The current `db_paths - scanned_paths` set operation will include SSH-sourced files even if the SSH host is unreachable | SSH sources must register their remote paths with a `source_id` tag; deletion detection must be scoped per source and only run if that source sync completed successfully |
| `Chunk.embedding_model_version` field | Currently tracks text embedding model only; CLIP and InsightFace embeddings stored in separate Qdrant collections need equivalent version tracking | Extend Qdrant collection metadata (not SQLite) for CLIP/face version tracking; or add `modal_type` + `model_version` columns to `Chunk` |
| `AuthSettings` single-user design | `auth_username` and `auth_password` env vars exist; multi-user needs a `users` table | Migration plan: startup creates `users` table row from env vars if table is empty; env var code path removed after migration |
| SQLAlchemy sync engine | Current setup uses sync SQLAlchemy; adding SSH source (async by nature) and async file I/O at query time requires care | Keep sync engine for all DB operations; use `asyncio.to_thread()` for file I/O at query time; do not migrate to async SQLAlchemy — adds complexity for no benefit at this scale |

---

## Sources

- [PyMuPDF Memory Leak Issue #881](https://github.com/pymupdf/PyMuPDF/issues/881) — confirms `doc.close()` required
- [Surya OCR GitHub](https://github.com/datalab-to/surya) — 50 MB/item VRAM at default batch 256
- [Surya OCR 6/8 GB VRAM Issue #183](https://github.com/VikParuchuri/surya/issues/183) — batch size tuning
- [OpenCLIP GitHub](https://github.com/mlfoundations/open_clip) — model size/VRAM reference
- [HuggingFace CLIP Memory Leak Issue #26275](https://github.com/huggingface/transformers/issues/26275) — batched DataLoader memory leak
- [Qdrant Hybrid Search and BM42](https://qdrant.tech/articles/hybrid-search/) — IDF modifier requirement
- [Qdrant Sparse Vectors](https://qdrant.tech/articles/sparse-vectors/) — BM25 integration patterns
- [InsightFace ARM64 Issue #948](https://github.com/deepinsight/insightface/issues/948) — ARM64 compatibility
- [Immich ARM64 CUDA Discussion #10647](https://github.com/immich-app/immich/discussions/10647) — CLIP on ARM64
- [NVIDIA ONNX Runtime for Jetson](https://developer.nvidia.com/blog/announcing-onnx-runtime-for-jetson/) — JetPack-specific build
- [dustynv/onnxruntime Docker](https://hub.docker.com/r/dustynv/onnxruntime) — ARM64 ONNX Runtime image
- [Brandur: Password hashing migration to Argon2id](https://brandur.org/fragments/password-hashing) — migration strategy
- [RAG Reranking Bottleneck](https://ragaboutit.com/the-reranking-bottleneck-why-your-rag-retriever-is-hiding-the-best-documents/) — 200-500ms latency data
- [FFmpeg Frame Extraction Memory](https://community.databricks.com/t5/machine-learning/ffmpeg-frame-extraction-explodes-memory-how-to-mitigate/td-p/11292) — seek-based extraction pattern

---
*Pitfalls research for: PersonalSearch v2.0 — adding features to existing RAG stack*
*Researched: 2026-03-11*
