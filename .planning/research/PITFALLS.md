# Pitfalls Research

**Domain:** Personal RAG search / local file indexing with multimodal capabilities
**Researched:** 2026-03-06
**Confidence:** MEDIUM (based on training data through early 2025; no live web verification available)

## Critical Pitfalls

### Pitfall 1: Naive Chunking Destroys Retrieval Quality

**What goes wrong:**
Files are chunked by fixed character/token counts with no awareness of document structure. A paragraph gets split mid-sentence across two chunks. Tables get shredded. Code functions get bisected. At query time, the retrieved chunk is a meaningless fragment that the LLM cannot reason over, producing garbage answers despite the "right" file being in the index.

**Why it happens:**
Fixed-size chunking is the default in every tutorial and most libraries (LangChain's RecursiveCharacterTextSplitter, LlamaIndex's SentenceSplitter). Developers ship it and never look at what chunks actually contain. The system "works" on simple test queries, so nobody notices until real queries fail.

**How to avoid:**
- Use structure-aware chunking per file type: Markdown by headers, code by function/class boundaries, PDFs by section headings, spreadsheets by row groups.
- Implement chunk overlap (10-20% of chunk size) to preserve context at boundaries.
- Add parent-child chunk relationships: store small chunks for embedding precision but retrieve the parent (larger surrounding context) for the LLM. This is the "small-to-big" retrieval pattern.
- Build a chunk quality audit: randomly sample 50 chunks and manually inspect whether they are coherent standalone units. Do this for every new file type you support.

**Warning signs:**
- Retrieved chunks start or end mid-sentence.
- LLM answers say "based on the provided context, I cannot determine..." despite the answer existing in the source file.
- Search quality varies wildly between file types (works great for .md, terrible for .xlsx).

**Phase to address:**
Indexing pipeline phase (Phase 1 or 2). This is foundational -- bad chunks poison everything downstream. Must be right before scaling to all file types.

---

### Pitfall 2: Embedding Model Mismatch Between Indexing and Query Time

**What goes wrong:**
The embedding model is swapped, upgraded, or configured differently between when documents were indexed and when queries are embedded. Vectors are no longer in the same space. Retrieval returns random results. Worse: this can be silent -- cosine similarity still produces numbers, they're just meaningless.

**Why it happens:**
- Ollama auto-updates models, and a new version of the same model name may produce different embeddings.
- Different hardware (4070 Ti vs Jetson Xavier) runs different quantizations of the same model, producing subtly different vectors.
- Developer upgrades to a better embedding model but forgets to re-index.
- Model loading code differs between environments (float16 vs float32 vs int8).

**How to avoid:**
- Pin embedding model versions explicitly (by hash/digest, not just name).
- Store the model identifier and version in a metadata table alongside the vector index.
- Build a startup check: compare current model config against stored metadata; refuse to serve queries if mismatched, and prompt for re-indexing.
- When deploying across heterogeneous hardware, validate that the same model+quantization produces identical (or nearly identical) embeddings on a reference sentence. Test this once; if it diverges, centralize embedding to one machine.

**Warning signs:**
- Search quality suddenly degrades after a model update or environment change.
- The same query returns different results on different hardware.
- Re-indexed files behave differently from old-indexed files in search.

**Phase to address:**
Infrastructure/foundation phase. Model version tracking must be built into the schema from day one.

---

### Pitfall 3: VRAM Contention Between Embedding, LLM, and Face Recognition

**What goes wrong:**
The system tries to run the embedding model, the LLM for answer generation, and the face recognition model simultaneously on a 12GB GPU. OOM crash. Or worse: silent memory pressure causes CUDA to swap, and inference takes 60 seconds instead of 2.

**Why it happens:**
Each model is developed and tested in isolation. Embedding model: 1-2GB. LLM (7B q4): 4-6GB. Face recognition (InsightFace): 1-2GB. Individually they fit. Together they exceed 12GB, especially with KV cache and batch processing overhead. The Jetson Xavier with 8GB shared RAM is even more constrained.

**How to avoid:**
- Design for sequential model loading, not concurrent. Use a model manager that loads/unloads models as needed. Ollama does this for LLMs but you need the same pattern for embedding and face recognition.
- Separate indexing (embedding + OCR + face) from query serving (embedding + LLM). Never run both workloads simultaneously on the same GPU.
- On Jetson Xavier: use CPU-only embedding models (e.g., all-MiniLM-L6-v2 runs fine on CPU) or smaller quantized variants. Reserve GPU for LLM inference only.
- Profile actual VRAM usage for your specific model combination. Use `nvidia-smi` monitoring during realistic workloads, not just model loading.

**Warning signs:**
- Sporadic OOM errors that only happen during search while indexing is running.
- Query latency spikes unpredictably.
- Jetson Xavier locks up or kills processes during indexing.

**Phase to address:**
Architecture phase (when designing the service topology). Must decide on model loading strategy before building the inference pipeline.

---

### Pitfall 4: OCR Quality Varies Wildly and Poisons the Index

**What goes wrong:**
OCR on scanned PDFs, photographs of documents, and screenshots produces garbled text riddled with recognition errors. This garbage text gets embedded and indexed. Search queries match against OCR noise, returning irrelevant results. Worse: the LLM receives garbled text as context and confidently produces wrong answers based on misread content.

**Why it happens:**
Tesseract (the default OCR engine) works well on clean printed text but struggles with handwriting, low-resolution images, complex layouts (multi-column PDFs), tables, and non-Latin scripts. Developers test on clean PDFs and assume OCR "works." Real file collections contain photos of whiteboards, scanned receipts, screenshots with UI elements, and PDFs with mixed text/image regions.

**How to avoid:**
- Use a quality-aware OCR pipeline: run OCR, then score the output (heuristics: word count, character distribution, dictionary word ratio). Below a threshold, flag the file as "low-confidence OCR" in metadata.
- For PDFs: extract embedded text first (PyMuPDF/pdfplumber). Only OCR pages that have no embedded text layer. Many PDFs have selectable text and don't need OCR at all.
- Consider using a vision-language model (e.g., Qwen2-VL, LLaVA) for OCR on difficult images instead of Tesseract. These handle complex layouts better but are slower.
- Store OCR confidence scores alongside chunks so the search pipeline can downrank low-confidence matches.

**Warning signs:**
- Chunks containing mostly non-dictionary character sequences.
- Image-heavy files returning as matches for unrelated text queries.
- LLM answers containing obvious misreadings ("rn" instead of "m", "1" instead of "l").

**Phase to address:**
File processing pipeline phase. Must be addressed when building the OCR module, before bulk indexing.

---

### Pitfall 5: No Incremental Update Strategy Leads to Full Re-Index Hell

**What goes wrong:**
The initial architecture doesn't track which files have been indexed, at what modification time, with which embedding model version. When a file changes, the only option is to re-index everything. With 10K-100K files, a full re-index takes hours. Developers avoid re-indexing, so the index drifts from reality. Deleted files still appear in results. Modified files return stale content.

**Why it happens:**
Building the "happy path" (index all files) is straightforward. Tracking state for incremental updates requires a file metadata store with checksums, modification times, chunk-to-file mappings, and deletion detection. This is boring infrastructure work that gets deferred.

**How to avoid:**
- Design the metadata schema from day one with: file path, content hash (not just mtime -- mtime is unreliable across OS), embedding model version, chunk IDs, last indexed timestamp.
- Implement a three-way diff on each crawl: new files (hash not in DB), modified files (hash changed), deleted files (path in DB but not on disk).
- Use content-addressable chunk IDs (hash of chunk content) so identical content across files shares embeddings.
- Build the incremental pipeline first, then use "index all" as just the first run of the incremental pipeline (where everything is "new").

**Warning signs:**
- Indexing takes the same time regardless of how many files changed.
- Deleted files still appear in search results.
- No way to answer "when was this file last indexed?" or "is the index up to date?"

**Phase to address:**
Indexing pipeline phase (same as chunking). This is schema-level -- must be designed before writing any indexing code.

---

### Pitfall 6: Vector DB Choice Creates Deployment Lock-In

**What goes wrong:**
The project picks a vector database (Pinecone, Weaviate, Milvus, Qdrant) early and deeply couples the codebase to its API. Later, when deploying on Jetson Xavier (which can't run a full Milvus cluster) or wanting to switch for performance reasons, the entire retrieval layer needs rewriting.

**Why it happens:**
Vector DB marketing pushes proprietary features. Developers use DB-specific query syntax, filtering APIs, and hybrid search features directly in application code. There's no abstraction layer.

**How to avoid:**
- Use a lightweight, embedded vector DB for a personal-scale project (10K-100K files = 100K-1M chunks). This is not enterprise scale. SQLite with the `sqlite-vec` extension, ChromaDB, or LanceDB all work as embedded DBs that require no separate server process.
- Build a thin retrieval interface (search, insert, delete, filter) that hides the vector DB. If you switch, only the adapter changes.
- For this project's scale, pgvector in a PostgreSQL container is also viable and gives you relational metadata queries for free.
- Avoid Milvus/Weaviate/Qdrant server deployments unless you genuinely need horizontal scaling. For personal search, they're operational overhead with no benefit.

**Warning signs:**
- Vector DB uses more RAM than the actual application.
- Deployment requires a separate database cluster/service.
- Jetson Xavier can't run the chosen vector DB.
- Switching embedding dimensions requires recreating the entire collection.

**Phase to address:**
Foundation/architecture phase. Database choice is an early, high-impact decision.

---

### Pitfall 7: Relevance Evaluation That's Either Too Strict or Too Permissive

**What goes wrong:**
The system has a relevance check before LLM generation (good design, per PROJECT.md). But the threshold is wrong. Too strict: almost every query falls through to web search, defeating the purpose of local search. Too permissive: the LLM gets irrelevant context and hallucinates answers that sound plausible but are sourced from the wrong files.

**Why it happens:**
Relevance thresholds are set once during development with a handful of test queries. Real queries have enormous variance in how well they match indexed content. Cosine similarity scores are not calibrated -- a 0.7 might be excellent for one embedding model and mediocre for another. There's no feedback loop to tune the threshold.

**How to avoid:**
- Use a cross-encoder reranker (not just cosine similarity) for the final relevance decision. Cross-encoders like `ms-marco-MiniLM` are small, fast, and dramatically better at distinguishing relevant from irrelevant pairs.
- Implement a two-tier threshold: above T1 = definitely relevant, below T2 = definitely irrelevant, between T1 and T2 = present results but flag uncertainty to the user.
- Build a small evaluation set: 20-30 queries with known-good answers. Test threshold changes against this set. Without this, tuning is guesswork.
- Log every query + retrieved chunks + relevance scores. Review periodically to calibrate.

**Warning signs:**
- Most queries trigger web fallback despite relevant local files existing.
- Or: answers cite files that have nothing to do with the query.
- Relevance scores cluster in a narrow band (all 0.6-0.7) making the threshold meaningless.

**Phase to address:**
Search/retrieval phase. Must be tuned after initial indexing is complete and real queries can be tested.

---

### Pitfall 8: Face Recognition at Personal Scale is Harder Than Expected

**What goes wrong:**
Face recognition works on test photos (front-facing, well-lit, one person) but fails on real personal photo collections: group photos, side angles, blurry party shots, old photos, children at different ages, photos with sunglasses/masks. The false positive rate makes the feature untrustworthy.

**Why it happens:**
InsightFace/ArcFace models are trained on curated datasets. Personal photos are uncurated. Developers test on 10 photos of 3 people and declare it working. Real deployment involves thousands of photos, dozens of people, varying quality, and edge cases that compound.

**How to avoid:**
- Treat face recognition as a "suggest and confirm" feature, not automated tagging. The system proposes face matches; the user confirms. This builds a feedback loop and avoids silent misidentification.
- Set the matching threshold conservatively (high similarity required). False negatives (missing a match) are much less harmful than false positives (misidentifying someone).
- Store face embeddings separately from text embeddings (different model, different vector space, different DB collection).
- Support manual corrections: user says "this is not Person X" and the system learns.
- Defer face recognition to a later phase. It's a differentiator, not table stakes. Getting text search right first is more valuable.

**Warning signs:**
- More than 10% of face tags are wrong when spot-checking.
- The same person gets different identities across photos.
- Group photos produce nonsensical tags.

**Phase to address:**
Later phase (Phase 3+). Not an MVP feature. Build after text search is solid.

---

### Pitfall 9: Passing Full File Content to LLM Exceeds Context Window

**What goes wrong:**
PROJECT.md specifies "Full file content passed to local LLM." A single spreadsheet, codebase file, or long PDF can be 50K+ tokens. Local LLMs (7B-13B parameter) typically have 4K-8K context windows with acceptable quality. Even models advertising 32K-128K context often degrade significantly in quality beyond 8K tokens. The LLM receives truncated content or produces incoherent answers.

**Why it happens:**
The design assumes the LLM can handle arbitrary file sizes. Cloud LLMs (GPT-4, Claude) handle 100K+ tokens, so the assumption carries over. But local models on 12GB VRAM cannot match this -- longer context means more KV cache memory, slower inference, and worse attention quality.

**How to avoid:**
- Design for "relevant excerpts + metadata" not "full file content." Pass the top-K relevant chunks plus file metadata (name, path, type, size, creation date).
- If the user explicitly wants the full file, implement a "read file" mode that streams/paginates the content rather than stuffing it into one LLM call.
- Use chunk-level retrieval but include surrounding context (the parent-chunk pattern from Pitfall 1).
- For large files, generate and cache per-file summaries during indexing. Pass the summary + specific relevant chunks to the LLM.
- Set a hard token budget per LLM call and warn when retrieved content exceeds it.

**Warning signs:**
- LLM responses take 30+ seconds for queries matching large files.
- Answers ignore content that appears late in the context.
- OOM errors during answer generation (distinct from Pitfall 3 -- this is context-length OOM, not model-loading OOM).

**Phase to address:**
LLM integration phase. Design the prompt construction pipeline with token budgets from the start.

---

### Pitfall 10: Heterogeneous Deployment Without a Unified Configuration System

**What goes wrong:**
The system needs to run on Windows 4070 Ti, Jetson Xavier, and VPS -- each with different GPU capabilities, VRAM, CPU cores, and storage. Hardcoded paths, model sizes, batch sizes, and concurrency settings break on each new target. Every deployment becomes a custom debugging session.

**Why it happens:**
Development happens on one machine (probably the Windows PC with 4070 Ti). Settings that work there get committed. Nobody tests on Xavier until late. The VPS has no GPU, requiring a completely different inference backend. Each environment needs different model quantizations, batch sizes, and resource limits.

**How to avoid:**
- Build a hardware profile system early: detect available GPU, VRAM, CPU cores, and RAM at startup. Select model sizes and batch configurations automatically.
- Use environment-specific config files (not env vars for complex configs). Example: `config.4070ti.yaml`, `config.xavier.yaml`, `config.vps-cpu.yaml`.
- Define minimum viable hardware requirements per feature. Face recognition might be 4070 Ti-only. LLM inference on VPS might require an API fallback.
- Test on all target hardware early and continuously, not just before release. Use CI/CD that runs smoke tests on each platform.

**Warning signs:**
- "Works on my machine" conversations.
- Deployment instructions contain manual steps per platform.
- Environment-specific if/else blocks scattered throughout code.

**Phase to address:**
Infrastructure/containerization phase (early). Hardware abstraction must be designed before feature code is hardware-aware.

---

## Technical Debt Patterns

| Shortcut | Immediate Benefit | Long-term Cost | When Acceptable |
|----------|-------------------|----------------|-----------------|
| Single flat folder for all chunks in vector DB (no collection/namespace separation) | Simpler setup | Cannot query by source type, cannot re-index one source without touching all | Never -- namespace by source from day one |
| Storing file content in the DB alongside embeddings | Simplifies retrieval code | DB size balloons (10x-100x), backups become unwieldy, violates PROJECT.md constraint | Never -- project explicitly requires references-only storage |
| Hardcoding embedding dimensions | Works for current model | Switching models requires DB migration and full re-index | Early prototype only -- parameterize by Phase 2 |
| Synchronous OCR in the indexing pipeline | Simpler code flow | Single slow OCR blocks entire crawl; Tesseract on large PDFs can take minutes per page | Early prototype only -- must be async/queued before bulk indexing |
| Single-threaded file crawler | Works for small test sets | 100K files across network drives takes hours instead of minutes | MVP only -- parallelize before production |
| No query logging | Less infrastructure | Cannot tune relevance thresholds, cannot build evaluation sets, cannot detect degradation | Never -- log from day one, even to a simple JSON file |

## Integration Gotchas

| Integration | Common Mistake | Correct Approach |
|-------------|----------------|------------------|
| Ollama embedding API | Assuming Ollama embedding endpoint is as fast as dedicated servers. Ollama serializes embedding requests -- no batching. | Batch chunks locally and send them in groups. Or use sentence-transformers directly for embedding (faster for bulk). Reserve Ollama for LLM inference. |
| Tesseract OCR | Using default settings for all image types. Default DPI/PSM settings fail on screenshots and photos. | Set `--psm` per image type (6 for blocks of text, 3 for fully automatic). Pre-process images: deskew, binarize, upscale to 300+ DPI before OCR. |
| InsightFace/ArcFace | Loading the full face analysis pipeline (detection + alignment + recognition) when you only need embeddings. | Load only the recognition model for embedding extraction. Use a lightweight detector (RetinaFace or SCRFD) separately. Reduces VRAM by ~40%. |
| Container GPU passthrough | Assuming Docker GPU passthrough works the same on Windows (WSL2), Linux (native), and Jetson (JetPack/l4t). | Use NVIDIA Container Toolkit on Linux/WSL2. On Jetson, use l4t-base containers with JetPack-matched CUDA. Test GPU access in container on each platform before building features. |
| Web search fallback | Calling a search API synchronously and blocking the response. API latency (500ms-2s) makes the UI feel broken. | Stream the response: show local results immediately, then append web results when they arrive. Use server-sent events or WebSocket for progressive rendering. |
| pdfplumber / PyMuPDF | Using one library for all PDF operations. PyMuPDF is fast for text extraction but poor at table extraction. pdfplumber handles tables but is 5-10x slower. | Use PyMuPDF for text extraction (fast path), fall back to pdfplumber only for pages detected as table-heavy. |

## Performance Traps

| Trap | Symptoms | Prevention | When It Breaks |
|------|----------|------------|----------------|
| Re-embedding queries on every search | Query latency includes embedding time (50-200ms on GPU, 500ms+ on CPU) | Cache query embeddings for repeated/similar queries. Use a query embedding cache with TTL. | Noticeable at any scale on CPU, tolerable on GPU until high query volume |
| Loading all chunks into Python for filtering | RAM usage spikes, GC pauses | Push filtering (date range, folder, file type) to the vector DB as metadata filters, not post-retrieval Python filtering | Breaks at 500K+ chunks (2-4GB RAM just for metadata) |
| Embedding large files as single chunks | Embedding models have 512 token limits (most SBERT models). Content beyond 512 tokens is silently truncated. | Chunk before embedding. Verify chunk sizes against model's max_seq_length. | Breaks immediately for any file over ~1 page of text -- but silently (no error, just bad embeddings) |
| Full table scan for deletion detection | Crawl compares every file path against every DB record | Maintain a file_path index. Use set operations (paths on disk minus paths in DB = deletions). | Breaks at 50K+ files -- O(n*m) becomes minutes |
| Synchronous face detection on all images | Indexing crawl stalls on images -- face detection is 200-500ms per image | Run face detection as a separate background job. Index text content first, add face embeddings asynchronously. | Breaks at 1000+ images in a single crawl |

## Security Mistakes

| Mistake | Risk | Prevention |
|---------|------|------------|
| Exposing the search API without auth on VPS | Anyone can search your personal files | Implement auth from day one, even for "just testing." Use reverse proxy (Caddy/nginx) with mTLS or at minimum HTTP basic auth. PROJECT.md specifies basic auth -- enforce it. |
| Storing file paths that reveal directory structure | Search results leak organizational structure, usernames, project names | This is by design for this project (source traceability). But: restrict API access, don't expose the search UI to the public internet without auth. |
| Running Ollama/vLLM with default settings (bound to 0.0.0.0) | LLM endpoint is accessible to anyone on the network | Bind inference servers to 127.0.0.1 or container-internal network. Only the search API should be externally accessible. |
| OCR/indexing path traversal | Malicious filenames (e.g., `../../etc/passwd.pdf`) could cause the crawler to access unintended paths | Canonicalize all file paths. Validate that resolved paths are within configured crawl roots. |
| Web fallback leaking query content to external APIs | Personal/sensitive queries sent to external search engines | Document which queries trigger web fallback. Allow users to disable web fallback per-query. Consider privacy-respecting search APIs (SearXNG self-hosted). |

## UX Pitfalls

| Pitfall | User Impact | Better Approach |
|---------|-------------|-----------------|
| No indication of search scope/freshness | User doesn't know if results include recent files or if the index is stale | Show "index last updated: X hours ago" on search page. Show file modification dates in results. |
| Showing raw chunk text instead of file context | User sees a disconnected paragraph with no surrounding context | Show the chunk highlighted within its surrounding context. Link to full file. Show which section/page the chunk came from. |
| Two-perspective answers without source differentiation | User can't tell which perspective is better supported | Label each perspective with its source files and relevance scores. Let the user judge credibility. |
| No "empty state" guidance | New user searches before index is built, gets zero results, thinks system is broken | Show indexing progress. If index is empty/small, show setup instructions instead of "no results." |
| Returning 50 results with no ranking explanation | User doesn't know why result #1 is ranked above #5 | Show relevance indicators (score bar, keyword highlights). Group by source file. Allow re-sorting by date, relevance, file type. |
| Face search that requires exact face crop upload | User has to manually crop a face from a photo before searching | Accept full photos and detect faces automatically. Let user click on the detected face to search for. |

## "Looks Done But Isn't" Checklist

- [ ] **Chunking pipeline:** Often missing handling for empty files, binary files, and encoding errors (UTF-16, Latin-1, etc.) -- verify with a corpus that includes non-UTF-8 files
- [ ] **Incremental indexing:** Often missing handling for moved/renamed files (same content, new path) -- verify that moving a file doesn't create a duplicate in the index
- [ ] **OCR pipeline:** Often missing PDF page-level extraction (whole PDF treated as one chunk) -- verify that a 50-page PDF produces per-page or per-section chunks
- [ ] **Search filters:** Often missing date range filter integration with vector search (filter applied after retrieval, missing relevant results) -- verify filters are pushed to the DB query
- [ ] **Face recognition:** Often missing handling for photos with no faces (the pipeline errors instead of skipping) -- verify with a corpus of landscape/object photos
- [ ] **Containerized deployment:** Often missing GPU driver compatibility checks at startup -- verify container starts gracefully on CPU-only host with degraded functionality
- [ ] **Web fallback:** Often missing timeout handling -- verify behavior when the web search API is down or slow (should degrade to local-only, not hang)
- [ ] **Two-perspective answers:** Often missing when only one chunk is retrieved -- verify behavior with sparse results (should give one good answer, not force two bad ones)

## Recovery Strategies

| Pitfall | Recovery Cost | Recovery Steps |
|---------|---------------|----------------|
| Bad chunking strategy | MEDIUM | Re-index affected file types with new chunking logic. If chunk IDs are content-addressed, old chunks can be garbage collected. Takes hours for full re-index but no data loss. |
| Embedding model mismatch | HIGH | Full re-index required. No way to partially fix -- all vectors must be from the same model. Plan 4-8 hours for 100K files. |
| VRAM OOM in production | LOW | Add model loading guards and sequential loading. Does not require re-indexing. Deploy config change + restart. |
| OCR garbage in index | MEDIUM | Re-run OCR pipeline on flagged files with better preprocessing. Requires identifying which files have bad OCR (search for low-confidence chunks). |
| No incremental updates (full re-index required) | HIGH | Retroactively adding file tracking requires a full re-index anyway to populate the metadata. Design it right from the start. |
| Wrong vector DB choice | HIGH | Data migration between vector DBs is poorly supported. Usually requires re-embedding everything. An abstraction layer from the start makes this MEDIUM instead. |
| Relevance threshold too strict/permissive | LOW | Adjust threshold, no re-indexing needed. But: without query logs, you're guessing. Recovery is easy; diagnosis is hard without logging. |

## Pitfall-to-Phase Mapping

| Pitfall | Prevention Phase | Verification |
|---------|------------------|--------------|
| Naive chunking | Indexing pipeline (Phase 1-2) | Manual inspection of 50 random chunks across 5+ file types shows coherent, standalone text units |
| Embedding model mismatch | Foundation/infrastructure (Phase 1) | Startup check compares stored model version against running model; mismatch blocks queries with clear error |
| VRAM contention | Architecture/infrastructure (Phase 1) | Simultaneous indexing + query serving on 12GB GPU completes without OOM; verified with nvidia-smi monitoring |
| OCR quality | File processing pipeline (Phase 2) | OCR confidence scoring implemented; low-confidence chunks are flagged in metadata; manual review of 20 OCR outputs shows >80% accuracy |
| No incremental updates | Indexing pipeline (Phase 1-2) | Modifying one file and re-running crawler only processes that file; deleting a file removes its chunks from the index |
| Vector DB lock-in | Foundation (Phase 1) | Retrieval interface abstraction exists; switching DB requires only a new adapter class, not application code changes |
| Relevance evaluation threshold | Search/retrieval (Phase 2-3) | Evaluation set of 30 queries exists; relevance threshold tested against evaluation set; both false-positive and false-negative rates measured |
| Face recognition brittleness | Face recognition (Phase 3+) | False positive rate measured on 100+ test photos; user confirmation flow exists; manual correction updates the model |
| Full file to LLM context overflow | LLM integration (Phase 2-3) | Token budget enforced; queries against files >10K tokens return chunked context, not full file; response quality verified |
| Heterogeneous deployment | Containerization (Phase 1) | Docker compose works on all three targets; hardware profile auto-detection tested on each platform |

## Sources

- Training data covering RAG system design patterns, post-mortems, and community discussions through early 2025
- Known failure modes from LangChain, LlamaIndex, ChromaDB, and Qdrant community forums
- InsightFace and Tesseract OCR documented limitations
- NVIDIA container toolkit and Jetson deployment guides
- Embedding model documentation (SBERT, Ollama embedding API behavior)

**Note:** Web search was unavailable during this research session. All findings are based on training data (confidence: MEDIUM). Specific version numbers and API behaviors should be verified against current documentation before implementation.

---
*Pitfalls research for: Personal RAG search / local file indexing*
*Researched: 2026-03-06*
