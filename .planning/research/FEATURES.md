# Feature Landscape

**Domain:** Personal RAG Search — v2.0 Full Pipeline
**Researched:** 2026-03-11
**Milestone:** v2.0 Full Search (subsequent milestone on top of v1.0 infrastructure)
**Overall confidence:** HIGH for pipeline patterns (verified via web search + authoritative sources); MEDIUM for specific UX behavior patterns

---

## Context: What v1.0 Already Provides

The following are **built and wired** in v1.0. Do not re-implement or redesign these:

- File crawler with incremental change detection (hash + mtime)
- Deleted file cleanup from index
- SvelteKit UI shell: search bar, results panel, dual-AI layout, filter controls, thumbnail area, source path display (all stub data)
- JWT auth with login/logout and session persistence
- Provider abstraction interfaces: embedding, LLM, vector DB — all swappable
- Streaming LLM response display (SSE-based, currently stubbed)
- Docker Compose for Windows 4070 Ti / Jetson Xavier / VPS targets
- Health check endpoints for all services

Everything in v2.0 **wires** the existing shell to real data or adds genuinely new capability. No rewrites of v1.0 components.

---

## Table Stakes

Features that must exist for v2.0 to function. Missing any of these means the product does not deliver on its promise.

### 1. Indexer Pipeline (Offline, Scheduled)

**What the user expects:** Files get indexed in the background automatically. After adding a path, those files are searchable within one indexing cycle.

**Concrete stages per indexing run:**

| Stage | What Happens | Per File Type |
|-------|--------------|---------------|
| 1. Discovery | Crawler walks configured source paths, compares hash+mtime to SQLite. New/changed files queued. | All types |
| 2. Content extraction | Text extracted from file into a raw text buffer | Docs (PDF/DOCX/XLSX/PPTX/TXT/code/MD). Images: no text extraction. Videos: no text extraction |
| 3. OCR | Images and scanned PDF pages sent through OCR model | Scanned PDFs, standalone images (JPEG/PNG/TIFF), images embedded inside DOCX/PDF |
| 4. Image embedding | CLIP encodes image to a 512-dim shared vision-language vector | Standalone images, video keyframes, images extracted from documents |
| 5. Face detection | InsightFace detects faces, produces one 512-dim ArcFace embedding per face detected | Any image file that passed stage 4 |
| 6. Text chunking | Extracted + OCR text split into 512-token overlapping chunks | All text-bearing files |
| 7. Text embedding | sentence-transformers encodes each chunk to a vector | All chunks from stage 6 |
| 8. Vector upsert | Text vectors → Qdrant text collection. Image vectors → Qdrant image collection | Separate Qdrant collections per vector space |
| 9. Metadata upsert | SQLite updated: file record, chunk records, face records | All types |

**Stage ordering constraints:**
- OCR must complete before chunking (OCR output feeds chunker)
- Image embedding and face detection run in the same image-load pass (load image once, run both models back-to-back)
- Vector upsert only after embedding completes (no partial writes)

**Incremental behavior:** Files with unchanged hash + mtime are skipped entirely — no re-extraction, no re-embedding. Only new/modified files go through all stages. Deleted file cleanup runs as a final pass each run.

**Scheduling requirements:**
- Manual trigger: POST /api/index/trigger (v1.0 stub exists — must be wired to real pipeline)
- Per-path manual trigger: POST /api/index/trigger?path_id=X
- Nightly scheduled run (APScheduler cron, configurable time)
- Quick scan every 2 hours (mtime only, no hash comparison for speed)

**Complexity:** High. Central to the entire system. Multiple ML models, multiple file types, multiple DB writes per file.
**v1.0 dependency:** CrawlService + incremental detection are built. All nine stages are new additions in v2.0 on top of the existing crawler.

---

### 2. Text Content Extraction

**What the user expects:** Documents are searchable by their text content.

**Per file type:**

| Format | Extractor | Notes |
|--------|-----------|-------|
| PDF (text layer present) | PyMuPDF direct extraction | Fast, no GPU. Detect scanned pages by comparing extracted char count to page area. If ratio < threshold, fall back to OCR |
| PDF (scanned, no text layer) | PyMuPDF renders page → OCR | Renders each page as an image, passes to Surya/Tesseract |
| DOCX | python-docx | Extract text runs and paragraphs. Separately extract any embedded images for the image pipeline |
| XLSX | openpyxl | Extract cell text and values. Group by sheet and row-range for chunking context |
| PPTX | python-pptx | Extract text frames per slide. Treat slides as natural chunking boundaries |
| Plain text, markdown | Built-in read, UTF-8 decode | Preserve line structure for chunking |
| Code files | Built-in read | Attempt function/class boundary detection; fall back to character split |
| Other formats (ODT, RTF, EPUB) | pypandoc | Convert to plain text as fallback |

**Critical rule:** Extracted text is NOT stored in SQLite. Only the path, chunk metadata, and vector references are stored. At query time, the file is re-read from disk to build LLM context. This keeps storage lightweight and avoids stale copies.

**Complexity:** Medium. Well-solved problem with mature libraries. Edge cases are corrupted files (handle with try/except + skip + log), mixed-content PDFs (text + scanned pages), and encoding errors (fallback to latin-1).
**v1.0 dependency:** File type detection and crawler are built. Extraction inserts as a new stage after file discovery.

---

### 3. OCR Pipeline

**What the user expects:** Photos of documents, receipts, whiteboards, and scanned PDFs are searchable by their text content.

**Implementation:**
- **Primary (GPU available):** Surya OCR — line-level detection + recognition, 90+ languages, ~2x accuracy of Tesseract on varied layouts
- **Fallback (CPU-only, Jetson/VPS):** Tesseract 5.x — mature, reliable for clean text, sufficient for most personal documents

**When OCR runs:**
- Standalone images (JPEG, PNG, TIFF, BMP, WebP)
- PDF pages where text extraction yields inadequate results (ratio check)
- Images embedded inside DOCX or PPTX files (extracted by python-docx/python-pptx before OCR)

**OCR output:** Plain text string per page/image. Store OCR confidence score in SQLite metadata for quality filtering at query time.

**Hardware strategy:** On RTX 4070 Ti, run Surya on GPU — batched processing, ~0.13s/image. On VPS (no GPU), Tesseract on CPU — ~20-30 pages/minute. Sufficient for nightly batch indexing.

**Complexity:** Medium. Model loading adds startup time — load once and keep in memory during indexing run. Surya requires CUDA on Windows; ensure NVIDIA Container Toolkit is wired for the GPU passthrough.
**v1.0 dependency:** Hardware profile detection (GPU type, VRAM) already built — use it to select Surya vs Tesseract.

---

### 4. File-Type-Aware Chunking

**What the user expects:** Search results point to meaningful passages, not arbitrary text blobs cut mid-sentence.

**Chunking strategies by file type:**

| File Type | Strategy | Chunk Boundary |
|-----------|----------|---------------|
| PDF | Page-aware split | Section headings > page breaks > paragraph breaks |
| Code | Recursive character split with structure preference | Function/class boundaries where detectable; 512-token fallback |
| Spreadsheet | Row-group split | Sheet name + row range as chunk header for context |
| Presentation | Slide-aware split | One chunk per slide (slide title + body text) |
| Long prose (books, lengthy reports) | Recursive character split | 512 tokens, 50-token overlap |
| Short files (< 512 tokens total) | No split | Single chunk = whole file content |

**Metadata per chunk:** file_id, chunk_index, page_number (PDFs), sheet_name (XLSX), qdrant_point_id. This metadata is stored in SQLite `chunks` table.

**Anti-feature:** Do NOT implement hierarchical chunking (parent summary chunks + child detail chunks) for v2.0. This doubles index size and adds retrieval complexity with marginal quality gain for a personal file collection. Flat chunks with per-chunk metadata are sufficient.

**Complexity:** Medium. Recursive character splitting is ~30 lines of code or use `langchain-text-splitters.RecursiveCharacterTextSplitter` (import only this one component — do not import anything else from LangChain). Code boundary detection is the only tricky part.

---

### 5. Real LLM Answering via Ollama

**What the user expects:** A real, streaming answer grounded in their actual files — not a fake loading animation.

**What must be wired:**
- Replace stub SSE stream with actual Ollama `/v1/chat/completions` call with `stream=true`
- Two separate calls for dual-answer layout — identical context, different system prompts emphasizing different analytical angles
- Each answer followed by source list (file paths + chunk snippets, already in UI shell)

**LLM context strategy — this determines answer quality:**

| File size relative to context window | Strategy |
|--------------------------------------|----------|
| Fits entirely (< ~6,000 tokens for 8b model) | Load full file text at query time, pass everything |
| Exceeds context window | Pass: matched chunks + ±5 pages surrounding match + first 5 pages + last 5 pages of file |

**Why first/last pages matter:** Introductions contain definitions, summaries, and document scope. Conclusions contain findings and decisions. The "answer" to a query may be at the edges even when the keyword match is in the middle.

**The "lost in the middle" problem (MEDIUM confidence):** Research from Databricks and deepset confirms that LLMs perform poorly on information buried mid-context even when it is technically included. The ±5 pages strategy puts the most relevant content near the context front.

**Relevance gate before LLM generation:**
1. Score the top retrieved chunk with the cross-encoder reranker
2. If score < threshold (empirical starting point: 0.3), skip LLM generation entirely
3. Return search results only, with message: "Low confidence — local files may not contain the answer"
4. Set `web_fallback_triggered = true` flag in API response for frontend

**Complexity:** Medium. Ollama integration is a few HTTP calls via the existing LLM provider interface. Context assembly (re-reading file, slicing pages with PyMuPDF) requires careful edge case handling for large files.
**v1.0 dependency:** SSE streaming display, DualAnswerLayout, and Ollama provider interface all exist. This stage wires them to real data.

---

### 6. Hybrid Search (Vector + BM25 + Reranking)

**What the user expects:** Both exact queries ("invoice Q3 2024") and conceptual queries ("my financial documents from last year") return relevant results.

**Why vector search alone is insufficient:**
- Exact identifiers (invoice numbers, file names, dates, code symbols) are poorly represented in embedding space
- Semantic similarity misses precise terminology even when the exact term is critical
- BM25 excels at exact matches and rare terms; vectors excel at synonyms and paraphrase

**Pipeline:**

```
Query text
    |
    ├── sentence-transformers encode → text vector → Qdrant cosine search → top-50 ranked list
    ├── BM25 search over in-memory index of all text chunks → top-50 ranked list
    └── CLIP text encode → image vector → Qdrant image search → top-20 ranked list
    |
    v
Reciprocal Rank Fusion (RRF): merge three ranked lists
    |
    v
Apply filter constraints (directory, file type, date range) via Qdrant payload filters
    |
    v
Cross-encoder reranking: top-20 fused candidates scored pair-wise against query
(cross-encoder/ms-marco-MiniLM-L-6-v2 via sentence-transformers — 22MB model, fast)
    |
    v
Final ranked results (top 10 displayed)
```

**BM25 implementation:** `rank_bm25` Python library — pure Python, in-process, no additional service. BM25 index is built from all text chunks in SQLite at startup and after each indexing run. Fit in memory even at 100K chunks.

**Anti-feature:** Do NOT add Elasticsearch or OpenSearch just for BM25. This would add a separate service, Docker container, and operational complexity for a feature that `rank_bm25` handles in 5 lines of code.

**Cross-encoder reranking (2025 benchmark):** Cross-encoder-based hybrid pipelines achieve MRR@5 of 76.46% vs 62.19% for BM25 alone. The reranking step is the single highest-ROI improvement over pure retrieval.

**Complexity:** Medium. Three parallel retrievals, RRF fusion (~15 lines), and a cross-encoder scoring loop. Each component is a library call.
**v1.0 dependency:** Qdrant provider interface built. BM25 index is new state that must be rebuilt after each indexing run.

---

### 7. Multi-User Profiles + Group-Based Access Control

**What the user expects:** Log in as their account, see only the files they are authorized to access. Admin manages who can see what.

**Access model:**
- Users belong to one or more groups
- Source paths (index directories) are assigned to groups
- On every search query, a Qdrant payload filter restricts results to paths accessible by the requesting user's groups
- No post-filtering in Python — the vector DB enforces scoping before results are returned

**Database additions required:**

| Table | Columns | Purpose |
|-------|---------|---------|
| `users` (upgrade existing) | user_id, username, password_hash, is_admin, created_at | Replace plaintext password |
| `groups` | group_id, group_name | User groupings |
| `user_groups` | user_id, group_id | Many-to-many membership |
| `source_paths` | path_id, path, source_type (local/ssh), group_id, status, last_indexed_at | Managed index sources |
| `ssh_sources` | ssh_id, path_id, host, username, key_path, remote_path, local_cache_path | SSH connector config |

**JWT upgrade:** JWT payload must include `user_id` and `group_ids`. On every protected API call, group_ids are used to construct the Qdrant payload filter.

**Auth upgrade (breaking change):** v1.0 stores `AUTH_PASSWORD` as plaintext in environment variable. Multi-user requires per-user Argon2id-hashed passwords in the database. This is a migration — old env-var auth must be replaced.

**Admin UI (table stakes for multi-user to be usable):**
- List, create, delete users
- Set/reset passwords
- Assign users to groups
- Create, delete groups
- Create, delete source paths; assign paths to groups
- View indexing status per path

**Anti-feature:** Do NOT implement per-user Qdrant collections. This multiplies storage and index overhead by the number of users. A single collection with path-based payload filtering is correct. RBAC complexity (fine-grained per-file permissions) is also out of scope — group-level path visibility is sufficient.

**Complexity:** High. Touches auth, data model, query pipeline, and UI. Most cross-cutting feature in v2.0.
**v1.0 dependency:** JWT auth infrastructure is built. DB schema needs new tables. Password handling upgrade is a breaking change requiring migration.

---

### 8. SSH/SFTP Remote Source Connector

**What the user expects:** Configure a remote server, and files on it become searchable just like local files — without manually copying them.

**How it works:**

```
User adds SSH source (host, username, key path, remote path)
    |
    v
During indexing run for this source:
  [1] Paramiko SFTP client connects (key-based auth, no password prompts)
  [2] Walk remote_path — list all files with mtime + size
  [3] Compare against local cache manifest (ssh_cache SQLite table)
  [4] Download only new/changed files to local_cache_path (e.g. /data/ssh-cache/hostname/)
  [5] Process downloaded files through the normal local indexer pipeline — no code duplication
  [6] Store metadata path as "ssh://hostname/remote/path/to/file.pdf"
    |
    v
At query time:
  - Results show ssh:// path
  - "Open in Explorer" button is disabled (cannot open remote file locally)
  - "Copy path" copies the ssh:// URI for the user to use in their SSH client
```

**Key design principle:** SSH is a *source adapter*, not a separate indexer. Files are pulled to a local cache directory and fed through the identical local processing pipeline. All extraction, OCR, embedding, and chunking code is shared.

**Cache management:** When remote files are deleted, the ssh_cache manifest detects the absence on the next scan and triggers the standard deleted-file cleanup path.

**Paramiko capabilities used:** `paramiko.SSHClient`, `sftp.stat()` for mtime, `sftp.listdir_attr()` for directory listing, `sftp.get()` for download. Connection pooling via a single SFTP session per source per indexing run.

**Complexity:** Medium. Paramiko is well-documented and stable. Main complexity is cache manifest management when remote files are renamed or deleted.
**v1.0 dependency:** Provider abstraction pattern and incremental detection logic are built. SSH is a new source connector alongside the existing local crawler.

---

### 9. Frontend Directory Manager

**What the user expects:** A settings page where they see all configured paths, add new ones, trigger indexing, and watch progress — without touching config files or restarting Docker.

**Concrete UI elements required:**

| UI Element | Behavior |
|------------|----------|
| Source path list | All configured paths. Status badge: "Indexed" (green), "Indexing..." (spinner), "Error" (red + message), "Never indexed" (gray) |
| Last indexed timestamp | Shown per path |
| Add local path | Text input + server-side validation (path exists on host) + group assignment dropdown |
| Add SSH source | Form: hostname, username, SSH key path, remote path, group assignment |
| Remove path | Confirmation dialog. Removal does NOT purge existing indexed data (separate explicit action) |
| "Index now" button | Per-path. Triggers POST /api/index/trigger?path_id=X |
| "Index all" button | System-wide trigger |
| Progress detail | While indexing: current file being processed, count done/total, error count |
| Error detail | Expandable list of files that failed to index with error reason |

**Status endpoint design:** GET /api/index/status returns:
```json
{
  "paths": [
    {
      "path_id": 1,
      "path": "/home/user/documents",
      "status": "indexing",
      "current_file": "report.pdf",
      "files_processed": 142,
      "files_total": 891,
      "errors": 3,
      "last_indexed_at": "2026-03-11T02:00:00Z"
    }
  ]
}
```

Frontend polls this endpoint every 2 seconds during active indexing. On completion, switches to "Indexed" badge with timestamp.

**Anti-feature:** Do NOT implement WebSocket/SSE push for indexing progress in v2.0. Polling every 2 seconds is sufficient for a background job that runs over minutes. SSE for live progress is a v3 enhancement.

**Anti-feature:** Do NOT implement real-time file watching from this UI. Scheduled scans are sufficient.

**Complexity:** Medium UI (new Svelte page, form handling, polling logic) + Medium backend (status tracking in SQLite, CRUD endpoints for source paths).
**v1.0 dependency:** File crawler and POST /api/crawl (index trigger) already exist as stub. Need real path management CRUD, status tracking table, and wiring to real indexer.

---

### 10. Local File Opener (Windows Explorer Integration)

**What the user expects:** Click a result, Windows Explorer opens showing that file highlighted.

**How it works:**

```
Frontend: "Open in Explorer" button next to each result's file path
    |
    v (user clicks)
POST /api/open-file  { "path": "C:\\Users\\user\\Documents\\report.pdf" }
    |
    v (backend validates path is in files table, then:)
subprocess.Popen(['explorer.exe', '/select,', path])
    |
    v
Windows Explorer opens with the file selected and highlighted
```

**Security requirements:**
- Only accept paths that exist in the SQLite `files` table (reject arbitrary paths)
- Reject SSH-sourced paths (ssh:// prefix — cannot open remotely)
- Never use `shell=True` — pass as a list to avoid shell injection

**SSH-sourced files:** Disable the button, show tooltip "Remote file — use SSH to access". Display the ssh:// path for copy only.

**Alternative (rejected):** Registering a custom protocol handler (`search://open?path=...`) in the Windows Registry would allow direct client-side opens without a backend call. Complexity of registry edits + helper executable is not justified for a localhost-only tool.

**Complexity:** Low. Two lines of Python, one FastAPI endpoint, one Svelte button. Security path validation is the main consideration.
**v1.0 dependency:** Source paths already displayed and copyable in results UI. This adds an action button alongside the existing copy button.

---

## Differentiators

Features that go beyond baseline and make this system meaningfully better than a keyword search or basic RAG chatbot.

### 11. CLIP Image Semantic Search

**What the user experiences:** Type "sunset over mountains" and find photos matching the description — even if the filename is IMG_4832.jpg with no text metadata.

**How it works end-to-end:**

```
Indexing:
  Image file → PIL resize to 224x224 → CLIP image encoder → 512-dim vector
  Stored in Qdrant "images" collection with payload: {path, file_type, date_modified}

Query (text → image search):
  "sunset over mountains" → CLIP text encoder → 512-dim vector
  Cosine similarity search in Qdrant "images" collection → top-N image paths returned
  Thumbnails served via GET /api/thumbnail/{encoded_path}

Query (image upload → similar images):
  User uploads an image → CLIP image encoder → 512-dim vector
  Same cosine search in same collection → visually similar images returned
```

**The key insight:** CLIP places text and images in the same 512-dim vector space. Searching with text and searching with an image are identical operations — the query vector is just produced by a different encoder (text vs image tower). The Qdrant collection and search code are identical.

**Separate from text collection:** CLIP image vectors (512-dim) and text embedding vectors (768-dim for nomic-embed) are different dimensionalities and different semantic spaces — they must be in separate Qdrant collections.

**What makes it practically useful:** Finds images purely by visual content when filenames and metadata are absent, which is the normal state of personal photo libraries.

**Complexity:** Medium. `open_clip_torch` (ViT-B/32) is well-packaged. Main challenge is managing two Qdrant collections with different vector dimensions and routing image vs text queries appropriately.
**v1.0 dependency:** Qdrant provider interface exists. A second collection must be created for image vectors.

---

### 12. Video Keyframe Extraction

**What the user experiences:** Search for "my birthday party last year" and find video files containing relevant scenes — even though the video has no text metadata.

**How it works:**

```
Video file → ffmpeg extract frames:
  - Minimum 3 frames per video (evenly distributed)
  - 1 frame per minute for videos up to 10 minutes
  - For videos > 10 minutes: 1 frame per 2 minutes (cap at ~30 frames)

Each extracted frame → CLIP image embedding → stored in Qdrant images collection
Payload includes: {path: "video.mp4", frame_number: 42, timestamp_seconds: 84, file_type: "video"}

At query time:
  Video files surface in image search results
  Thumbnail shown is the most-relevant matching frame
  Result links to the video file path (not an extracted frame)
```

**Implementation:** `ffmpeg-python` or `cv2` (OpenCV) for frame extraction. Extracted frames are temporary (processed in memory or temp dir, not stored to disk).

**Frame selection strategy:** Uniform temporal sampling is sufficient for v2.0. Scene-change detection (comparing frame histograms or using TransNetV2) would produce better keyframes but adds significant complexity — defer to v3.

**Complexity:** Medium. ffmpeg/OpenCV for extraction is straightforward. The main consideration is not storing extracted frames to disk (process in-memory) to avoid storage bloat.
**v1.0 dependency:** Same CLIP embedding and Qdrant image collection as image semantic search. Video support is additive.

---

### 13. Face Detection + Name Tagging + Face Search

**What the user experiences:** Index a photo library, then tag "this cluster of faces = Mom". Later, search "photos of Mom" and find all of them instantly.

**System has three sub-systems:**

**Sub-system A — Detection and embedding (runs during indexing):**
```
Image → InsightFace detect_faces() → list of (bounding_box, 512-dim ArcFace embedding)
Each face embedding → SQLite faces table (no name assigned yet)
Face occurrence → SQLite face_occurrences table (face_id, image_path, bbox)
```

**Sub-system B — Clustering and tagging UI (runs on-demand):**
```
All unnamed face embeddings → KMeans or DBSCAN clustering on cosine similarity
Clusters displayed as grids of cropped face thumbnails (40x40px)
User sees: "Cluster #3 — 247 photos" → types "Mom" → clicks Save
All embeddings in that cluster get person_name = "Mom"

UI actions:
  - Tag cluster: assign name to all faces in cluster
  - Merge clusters: "these two clusters are the same person"
  - Split face: "this face doesn't belong in this cluster"
  - Ignore cluster: dismiss as "Unknown / not important"
```

**Sub-system C — Face-based search (runs at query time):**
```
"photos of Mom"
    → extract person name "Mom" from query
    → lookup ArcFace embedding prototype for "Mom" (average of all tagged embeddings)
    → cosine similarity search against all face_occurrences
    → return image_paths with matching faces

OR: user uploads a photo of a person
    → InsightFace detects face in uploaded photo
    → cosine similarity against all stored face embeddings
    → return images containing that face
```

**Why cluster-then-tag is the right UX:** Tag one cluster = tag hundreds of photos in one action. Per-photo tagging would be impractical at personal photo library scale (thousands of images). Systems like Peakto, Google Photos, and Apple Photos all use this cluster-and-confirm model.

**Anti-feature:** Do NOT auto-assign names to faces based on image metadata, EXIF, or any heuristic without explicit user confirmation. Auto-tagging errors silently corrupt search quality and are hard to undo at scale. Always require the user to confirm cluster identity.

**Complexity:** High. Three distinct sub-systems with their own data flows. Clustering quality directly affects tagging UX — too many clusters means tedious work; too few means false groupings.
**v1.0 dependency:** InsightFace is listed in STACK.md. Requires new SQLite tables (faces, face_occurrences). New Svelte page for the tagging UI.

---

### 14. Image Similarity Search

**What the user experiences:** See a photo in search results, click "Find similar" — get back visually related photos without typing anything.

**How it works:**

```
User sees Image A in results → clicks "Find similar"
    |
Frontend sends: POST /api/search  { "image_path": "/path/to/A.jpg", "mode": "similar" }
    |
Backend reads Image A from disk → CLIP image encoder → 512-dim vector
Same Qdrant cosine search used for all image queries
Returns visually similar images
```

**This is not a new pipeline.** It is the same CLIP image search used for text-to-image queries, with a different input source for the query vector. No additional infrastructure.

**Complexity:** Low. One frontend button + one backend path to re-encode an already-indexed image.
**v1.0 dependency:** Requires CLIP image search (#11) to be built first. Additive on top of it.

---

## Anti-Features

Features that appear valuable but add significant complexity without proportionate benefit for this project and milestone.

| Anti-Feature | Why Avoid | What to Do Instead |
|--------------|-----------|-------------------|
| Hierarchical chunking (parent/child) | Doubles index size, complex retrieval logic, marginal gain for personal files where documents are small | Flat 512-token chunks with rich per-chunk metadata |
| Real-time file watching (inotify/FSEvents) | Platform-specific, unreliable on network/external drives, temp-file false positives | Scheduled scans (nightly full, 2-hour quick). Manual trigger button in UI |
| Chat history / conversation threads | Personal search is stateless lookup. Session memory adds storage, session management, UI complexity for no clear benefit | Stateless query model — each query is independent |
| Custom URI protocol handler for file opener | Registry edits + helper executable. Not worth the install complexity for a localhost tool | Backend API endpoint calling subprocess.Popen(['explorer.exe', '/select,', path]) |
| Auto face-tagging without user confirmation | Silent errors corrupt search quality and are hard to undo. Privacy risk | Cluster-and-confirm tagging flow |
| Full document content in DB | Stale data when files change, doubles storage. Files already exist on disk | Path + metadata only. Re-read at query time |
| LangChain / LlamaIndex orchestration | Opaque behavior, hidden complexity, massive dependency chain for a pipeline that is better implemented explicitly and testably | Custom pipeline — each stage is a Python function, explicit, debuggable |
| Elasticsearch for BM25 | Separate Docker service, heap configuration, operational overhead — for a feature rank_bm25 handles in 5 lines | `rank_bm25` Python library in-process. Zero extra services |
| Per-user Qdrant collections | Storage and index overhead multiplied by user count. Makes multi-user prohibitively expensive | Single collection with path-based payload filtering for access scoping |
| Enterprise SSO/LDAP | Security audit required. Not appropriate for a personal/small-team tool at this stage | Simple JWT + Argon2id per-user credentials |
| Video transcript extraction (Whisper) | ffmpeg → Whisper pipeline is heavy (model download, long processing, separate GPU memory allocation). Transcription adds a new class of dependencies | CLIP image embeddings of keyframes covers core video searchability. Whisper in v3 if needed |
| Mobile native app | Separate codebase, separate release cycle. Web UI works on mobile browsers | Responsive web UI. PWA wrapper in v3 if desired |
| Custom embedding model training | Requires ML training infrastructure and ongoing maintenance. General-purpose models (nomic-embed, CLIP) work excellently for personal files | Pretrained models with ONNX export for hardware flexibility |
| Storing video frames to disk | Storage bloat — a 10-minute video at 1 frame/min generates 10 image files that duplicate content already on disk | Process frames in memory only. Thumbnails served by re-seeking the video at query time |

---

## Feature Dependencies

Build-order dependencies between v2.0 features.

```
v1.0 crawler + incremental detection (BUILT)
    |
    ├── Text extraction (PDF/DOCX/XLSX/PPTX/TXT/code)
    |       |
    |       └── File-type-aware chunking
    |               |
    |               └── Text embedding → Qdrant text collection
    |                       |
    |                       ├── BM25 index (built from same text chunks)
    |                       |
    |                       └── Hybrid search (vector + BM25 + reranking)
    |                               |
    |                               └── Real LLM answering (Ollama + context strategy)
    |
    ├── OCR pipeline (Surya/Tesseract)
    |       |
    |       └── Output feeds text chunking → same path as above
    |
    ├── CLIP image embedding → Qdrant image collection
    |       |
    |       ├── Image semantic search (text query → image results)
    |       ├── Image similarity search (image query → similar images)
    |       └── Video keyframe extraction → feeds CLIP embedding
    |
    ├── Face detection + embedding (InsightFace)
    |       |
    |       └── Face clustering → Name tagging UI → Face-based search
    |
    ├── Multi-user + groups + path scoping
    |       |
    |       ├── Auth upgrade (Argon2id — prerequisite for real multi-user)
    |       ├── Source paths table (prerequisite for directory manager)
    |       └── Qdrant payload filter on every search query
    |
    ├── SSH source connector (Paramiko)
    |       |
    |       └── Downloads files to local cache → feeds local indexer pipeline (no duplication)
    |
    └── Frontend directory manager
            |
            └── Requires: source_paths table + indexer status tracking in SQLite

Frontend stub removal (wire to real APIs):
    Requires ALL pipeline stages above to be functional before stubs can be removed
```

---

## MVP Recommendation for v2.0 Phases

Build in this order — each phase is independently shippable and unblocks the next.

**Phase 1 — Core text search pipeline (highest value, unblocks everything):**
1. Text extraction (PDF/DOCX/XLSX/PPTX/TXT/code/markdown)
2. File-type-aware chunking
3. Text embedding → Qdrant upsert
4. BM25 index + vector search + RRF fusion
5. Cross-encoder reranking
6. Real Ollama LLM answering (replace stub streaming)
7. Wire frontend: replace all stub data with real API responses

**Phase 2 — Image and visual search:**
1. CLIP image embedding for standalone images
2. Image semantic search (text → image)
3. Image similarity search (image → image, trivial once CLIP is built)
4. Video keyframe extraction + CLIP embedding
5. OCR for images and scanned PDFs (Surya on GPU, Tesseract fallback)
6. Embedded image extraction from DOCX/PDF → feed OCR + CLIP

**Phase 3 — Multi-user and source management:**
1. Auth upgrade to Argon2id (breaking — migration required)
2. User/group/source_paths data model
3. Path-scoped search via Qdrant payload filter
4. Admin UI (user/group/path CRUD)
5. Frontend directory manager (add/remove paths, trigger index, status polling)

**Phase 4 — Remote sources and file opener:**
1. SSH source connector (Paramiko-based, feeds local pipeline)
2. Local file opener endpoint (explorer.exe subprocess)

**Phase 5 — Face features (highest complexity, lowest dependency risk):**
1. Face detection + ArcFace embedding during indexing
2. Face clustering (KMeans/DBSCAN on embeddings)
3. Name tagging UI (new Svelte page with cluster display)
4. Face-based search at query time

**Image similarity search** is essentially free after Phase 2 CLIP — implement as a follow-on within Phase 2.

---

## Phase-Specific Complexity and Risk Notes

| Feature | Complexity | Key Risk | Mitigation |
|---------|------------|----------|------------|
| Text extraction | Medium | Corrupted/encrypted files crash pipeline | try/except per file + skip + error log |
| Chunking | Medium | Code file structure detection unreliable | Character-split fallback always works |
| OCR (Surya) | Medium | High startup time per run | Load model once, keep in memory for full indexing run |
| CLIP embedding | Medium | Two Qdrant collections with different dimensions | Test collection creation before wiring other features |
| Face detection | High | Clustering quality determines tagging UX | Tune distance threshold on real photo sample before shipping |
| Hybrid search + reranking | Medium | BM25 index out-of-sync after partial indexing runs | Rebuild BM25 index from scratch after each full indexing run |
| LLM context strategy | Medium | Large files exceed context and context window slicing is error-prone | Integration test with PDF > 100 pages before shipping |
| Multi-user + ACL | High | Auth migration breaks existing login | Database migration script + test against real login flow before shipping |
| SSH connector | Medium | Cache stale on remote file renames | Detect mtime change + size change as "modified" signal |
| Directory manager UI | Medium | Status polling while indexing runs may show stale state | Atomic status updates in SQLite; use `last_updated_at` timestamp for staleness detection |
| File opener | Low | Path traversal if validation is weak | Whitelist: only paths in `files` SQLite table are valid |
| Stub removal (wiring) | Medium | Many small wiring tasks; easy to miss edge cases | Contract test: every UI component has an integration test before stub removal |

---

## Sources

- [How to Build a Document Processing Pipeline for RAG with Nemotron | NVIDIA Technical Blog](https://developer.nvidia.com/blog/how-to-build-a-document-processing-pipeline-for-rag-with-nemotron/)
- [Chunking Strategies to Improve LLM RAG Pipeline Performance | Weaviate](https://weaviate.io/blog/chunking-strategies-for-rag)
- [Best Chunking Strategies for RAG in 2025 | Firecrawl](https://www.firecrawl.dev/blog/best-chunking-strategies-rag)
- [Long Context RAG Performance of LLMs | Databricks Blog](https://www.databricks.com/blog/long-context-rag-performance-llms)
- [Long-Context LLMs and RAG | deepset Blog](https://www.deepset.ai/blog/long-context-llms-rag)
- [Hybrid Search Revamped - Building with Qdrant's Query API | Qdrant](https://qdrant.tech/articles/hybrid-search/)
- [Optimizing RAG with Hybrid Search and Reranking | VectorHub by Superlinked](https://superlinked.com/vectorhub/articles/optimizing-rag-with-hybrid-search-reranking)
- [Integrating BM25 in Hybrid Search and Reranking Pipelines | DEV Community](https://dev.to/negitamaai/integrating-bm25-in-hybrid-search-and-reranking-pipelines-strategies-and-applications-4joi)
- [Retrieve and Re-Rank | Sentence Transformers documentation](https://sbert.net/examples/sentence_transformer/applications/retrieve_rerank/README.html)
- [Training and Finetuning Reranker Models with Sentence Transformers v4 | Hugging Face](https://huggingface.co/blog/train-reranker)
- [Semantic Image Search with OpenAI CLIP and Meta FAISS | Ultralytics](https://docs.ultralytics.com/guides/similarity-search/)
- [How to Build a Semantic Image Search Engine with Roboflow and CLIP | Roboflow](https://blog.roboflow.com/clip-semantic-search/)
- [Semantic Video Frame Search with OpenAI CLIP and Vector Database | Vultr Docs](https://docs.vultr.com/semantic-video-frame-search-using-openai-clip-and-vector-database)
- [AI Faces (InsightFace) plugin | ResourceSpace](https://www.resourcespace.com/knowledge-base/plugins/faces)
- [Photo Face Recognition Search | Peakto (Cyme)](https://cyme.io/en/products/peakto/features/face-tagging/)
- [Comparing PyTesseract, PaddleOCR, and Surya OCR on Invoices | Researchify.io](https://researchify.io/blog/comparing-pytesseract-paddleocr-and-surya-ocr-performance-on-invoices)
- [surya-ocr | PyPI](https://pypi.org/project/surya-ocr/)
- [show-in-file-manager | PyPI](https://pypi.org/project/show-in-file-manager/)
- [Open windows explorer with specific folder selected | GitHub Gist](https://gist.github.com/MattWoodhead/8acd76c7bda55031e12b8cf3ceeb7c3b)

---

*Feature research for: PersonalSearch v2.0 Full Search*
*Researched: 2026-03-11*
