# Project Research Summary

**Project:** PersonalSearch v2.0 — Full Search Pipeline
**Domain:** Self-hosted multi-modal RAG personal search (text, image, video, face)
**Researched:** 2026-03-11
**Confidence:** HIGH

## Executive Summary

PersonalSearch v2.0 extends a validated v1.0 foundation (FastAPI, SvelteKit 5, SQLite/SQLAlchemy 2.0, Qdrant, Ollama, Docker Compose, JWT auth) into a full multi-modal search pipeline. The architecture is well-understood: a scheduled offline indexer handles heavy ML processing (OCR, CLIP image embeddings, face detection, text extraction), while a lightweight real-time query service handles search, reranking, and LLM generation. The recommended approach is to build in strict dependency order — schema and auth foundation first, then text indexing, then search, then frontend wiring, then visual/face features — because no phase can be tested without its prerequisites and the risk of late-discovered integration breaks is high.

The key risk is the multi-target hardware constraint: the system must run on Windows (RTX 4070 Ti, 12 GB VRAM), Jetson Xavier (16 GB shared, ARM64), and a VPS (CPU-only). PyTorch-dependent components (Surya OCR, CLIP) require NVIDIA L4T wheels on Jetson — not PyPI wheels — and GPU memory budget must be profiled as a combined pipeline, not per-model in isolation. Several pitfalls are specific to this integration context and will not appear in greenfield RAG tutorials: Surya's default batch size exhausts 12 GB VRAM when the embedding model is also resident, PyMuPDF leaks native memory across exception paths in long batch runs, and BM25 IDF must be explicitly enabled via `Modifier.IDF` in Qdrant's sparse vector config or the keyword search component silently degrades to raw term-frequency matching.

The existing v1.0 stack eliminates most new dependencies: `qdrant-client>=1.17.0` already provides native BM25 sparse vectors, `sentence-transformers>=5.2.3` already includes the CrossEncoder reranker, and `pwdlib[argon2]` already has Argon2id available. New dependencies are scoped to extraction libraries (PyMuPDF, python-docx, openpyxl, python-pptx), OCR (surya-ocr + pytesseract fallback), visual ML (open-clip-torch, PyAV, insightface), and the SSH connector (paramiko). The over-engineering traps are clear: no Celery, no Elasticsearch, no LangChain, no per-user Qdrant collections.

## Key Findings

### Recommended Stack

The v1.0 stack is not re-researched — it is validated. v2.0 adds exactly these new dependencies: `pymupdf>=1.25.0` + `pymupdf4llm>=0.0.17` for PDF extraction (42ms vs 2.5s for alternatives), `python-docx>=1.1.2`, `openpyxl>=3.1.5`, `python-pptx>=1.0.2` for Office formats, `surya-ocr>=0.14.0` as primary OCR with `pytesseract>=0.3.13` as CPU fallback, `open-clip-torch>=2.32.0` with ViT-B/32 model for image embeddings (fits within 12 GB alongside other models), `av>=14.0.0` (PyAV) for video frame extraction via FFmpeg's C libraries, `insightface>=0.7.3` + `onnxruntime-gpu>=1.20.0` for face detection (CPU-only `onnxruntime` on Jetson), and `paramiko>=3.5.0` for SSH/SFTP.

**Core technologies:**
- `pymupdf` + `pymupdf4llm`: PDF extraction — 60x faster than pdfminer.six, with embedded image extraction built in
- `surya-ocr`: Primary OCR — GPU-accelerated, 90+ languages, layout-aware; Tesseract fallback for CPU targets
- `open-clip-torch` (ViT-B/32): CLIP image embeddings — maintained successor to openai/CLIP, ~0.9 GB VRAM fp16
- `av` (PyAV): Video keyframe extraction — codec-level keyframe access with zero process overhead, manylinux ARM64 wheels
- `insightface` (ONNX backend): Face detection + ArcFace embedding — hardware-agnostic, CPU mode confirmed on ARM64
- `paramiko`: SSH/SFTP connector — synchronous, matches the indexer's sync SQLAlchemy threading model
- Qdrant native BM25 (`Modifier.IDF`): Already in qdrant-client; no separate keyword search service needed
- `CrossEncoder` from sentence-transformers: Already installed; `ms-marco-MiniLM-L-6-v2` (22 MB) is the right model

**ARM64/Jetson constraint:** PyTorch for Surya and CLIP must come from NVIDIA's L4T index (`https://developer.download.nvidia.com/compute/redist/jp/v512`), not PyPI. `onnxruntime-gpu` has no ARM64 PyPI wheel — substitute CPU-only `onnxruntime`. Both are phase-level research flags for Jetson Dockerfile authoring.

### Expected Features

The v2.0 feature set is fully mapped with build-order dependencies established in FEATURES.md.

**Must have (table stakes):**
- Indexer pipeline (9 stages: discovery, extraction, OCR, CLIP embedding, face detection, chunking, text embedding, vector upsert, metadata upsert)
- Text content extraction for PDF/DOCX/XLSX/PPTX/TXT/code/markdown
- OCR pipeline (Surya GPU primary, Tesseract CPU fallback)
- File-type-aware chunking (slide-per-chunk for PPTX, page-aware for PDF, row-group for XLSX, 512-token recursive for prose)
- Real LLM answering via Ollama with SSE streaming (replaces existing stub)
- Hybrid search: vector + BM25 sparse + RRF fusion + CrossEncoder reranking (top-20 candidates, not 50)
- Multi-user profiles with group-based path visibility (Qdrant payload filtering, not per-user collections)
- SSH/SFTP remote source connector (paramiko, feeds local indexer pipeline without code duplication)
- Frontend directory manager (source CRUD, index trigger, 2-second polling for progress)
- Local file opener (subprocess.Popen to explorer.exe, path whitelist against SQLite files table)

**Should have (differentiators):**
- CLIP image semantic search (text query returns matching images by visual content, no filename metadata required)
- Video keyframe extraction + CLIP embedding (temporal sampling, processed in-memory, never written to disk)
- Image similarity search (trivially free once CLIP is built — same pipeline, different query source)
- Face detection + ArcFace embedding + cluster-and-confirm tagging UI + face-based search

**Defer (v3+):**
- Video transcript extraction (Whisper) — separate GPU memory allocation, new dependency class
- Real-time file watching (inotify/FSEvents) — platform-specific, false positives on external drives
- Scene-change detection for video keyframes (TransNetV2) — adds significant complexity for marginal gain
- Chat history / conversation threads — stateless query model is appropriate for personal search
- Mobile native app / PWA — responsive web UI works on mobile browsers

**Anti-features confirmed:** No Elasticsearch (Qdrant BM25 already covers it), no LangChain (explicit pipeline is debuggable), no hierarchical chunking (doubles index size, marginal gain for personal files), no per-user Qdrant collections (storage explodes with user count), no full document content in DB (stale copies, doubles storage).

### Architecture Approach

The architecture splits into two separate FastAPI services sharing a `uv` workspace: an **offline indexer** (heavy deps: Surya, CLIP, InsightFace, PyAV, all document extractors; APScheduler-driven) and a **real-time query service** (light deps: qdrant-client, sentence-transformers CrossEncoder, Ollama). The two services communicate only through shared Qdrant collections and SQLite. Three Qdrant collections are required with different vector dimensions: `text_chunks` (dense text + sparse BM25), `image_clips` (CLIP 512-dim), and `faces` (ArcFace 512-dim) — they cannot share a collection and must not mix vector spaces. The `SourceConnector` Protocol abstraction enables local and SSH sources to feed the same extraction pipeline without duplication.

**Major components:**
1. `IndexPipeline` + `ExtractionRouter` — orchestrates per-file extraction dispatch, chunking, embedding, and upsert; wraps existing `CrawlService` for file discovery
2. `QueryService` — hybrid search (Qdrant `Prefetch` + `Fusion.RRF`), cross-encoder reranking (top-20), relevance gate, LLM context assembly, dual SSE streaming
3. `SourceConnector` Protocol — `LocalSourceConnector` (wraps existing FileScanner) + `SSHSourceConnector` (paramiko SFTP)
4. New SQLite tables via Alembic `0002_v2_schema.py`: `sources`, `users`, `groups`, `user_groups`, `source_groups`, `faces`, `embedding_model_versions`; plus new columns on `files` and `chunks`
5. New frontend pages: `/sources` (DirectoryManager), `/admin` (UserManager), `/faces` (FaceTagging) — all existing UI stub components wired to real API endpoints

### Critical Pitfalls

1. **Surya default batch size OOMs the RTX 4070 Ti** — Set `RECOGNITION_BATCH_SIZE=100` (not the default 256) in Docker Compose. The text embedding model resident alongside Surya pushes past 12 GB combined. Use `hardware.py` to set batch sizes per detected GPU tier. Jetson Xavier: use 16/8.

2. **CLIP model size mismatch for 12 GB VRAM budget** — Use ViT-B/32 (0.9 GB fp16), never ViT-L/14 (3.5 GB). Profile the full combined pipeline, not models in isolation. Never run indexer and query service on the same GPU simultaneously.

3. **BM25 IDF not enabled in Qdrant sparse collection** — `SparseVectorParams(modifier=Modifier.IDF)` must be set at collection creation. Without it, BM25 degrades silently to raw term frequency. Add a collection config validation test at startup.

4. **PyMuPDF native memory leak in long batch runs** — Always use `with fitz.open(path) as doc:`. Add `gc.collect()` between batches of 100 PDFs. Monitor RSS in the indexer health endpoint. Unclosed docs cause monotonic memory growth and OOM-kill.

5. **PDF CMAP missing — silent garbage text extraction** — After PyMuPDF extraction, run a `text_quality_score()` heuristic (ratio of printable chars). Score < 0.4 triggers OCR even for text-layer PDFs. Without this, indexed files are unsearchable and garbage terms contaminate the BM25 index silently.

6. **Multi-user permission check is application-layer only** — SQLite has no row-level security. Every endpoint must apply the user group filter. Build a `PermissionFilteredQuery` base class into the service layer from Phase 1 — never rely on per-endpoint callouts that are easy to forget.

7. **Video frame extraction loads entire video into RAM with naive loop** — Use `ffmpeg -ss` seek-based extraction via PyAV. Never decode all frames into memory. A 2-hour 1080p video is ~1.3 TB raw; OOM-kill guaranteed on any `~/Videos` folder with long recordings.

## Implications for Roadmap

Based on the dependency graph established in FEATURES.md and the build ordering in ARCHITECTURE.md, a 9-phase structure is suggested. The ordering is non-negotiable: you cannot search what hasn't been indexed, cannot index without a schema, and cannot wire the frontend until real endpoints exist.

### Phase 1: Schema and Auth Foundation
**Rationale:** Every other phase depends on the DB schema and auth system. The `source_id` FK backfill and the auth breaking change (single-user env var to multi-user DB lookup) affect every subsequent phase. Do this first before any code relies on the old model.
**Delivers:** Alembic migration 0002, all new ORM models, users/groups tables, updated `get_current_user` returning full User object, sources CRUD endpoint
**Addresses:** Multi-user profiles foundation, source path management, auth upgrade to Argon2id
**Avoids:** Pitfall 12 (permission check architecture — bake `PermissionFilteredQuery` in from day one), schema migration without data migration (backfill `files.source_id` before FK becomes NOT NULL)
**Research flag:** Standard patterns — Alembic and SQLAlchemy well-documented. Skip research phase.

### Phase 2: Content Extraction Engine
**Rationale:** Extraction is testable in isolation without Qdrant or Ollama running. All downstream phases depend on extraction quality; bugs found here are cheap, bugs found in Phase 5 require re-indexing everything.
**Delivers:** `ExtractionRouter`, `TextExtractor` (PyMuPDF/python-docx/openpyxl/python-pptx), `OCRExtractor` (Surya + Tesseract), `ChunkingEngine` (file-type-aware)
**Addresses:** Text content extraction, OCR pipeline, file-type-aware chunking
**Avoids:** PDF CMAP garbage text (quality score heuristic), PyMuPDF memory leak (context manager from day one), Surya batch size (configure in hardware.py before first OCR run)
**Research flag:** Standard patterns for extraction libraries. Jetson-specific Surya Dockerfile (L4T PyTorch URL) needs phase-level research when writing `compose.jetson.yml`.

### Phase 3: Full Text Indexing Pipeline
**Rationale:** Connects extraction output to Qdrant and SQLite. Once complete, files are searchable by text — the core value proposition is functional before the query service is built.
**Delivers:** `SourceConnector` Protocol, `LocalSourceConnector`, `IndexerService`, sparse vector support in `VectorDBProvider`, `/api/index/run` + APScheduler, `text_chunks` Qdrant collection with dense + sparse BM25 vectors
**Addresses:** Indexer pipeline (all 9 stages for text), scheduled and manual trigger, incremental indexing
**Avoids:** BM25 IDF disabled (`Modifier.IDF` at collection creation + validation test), score normalization mismatch (use `Prefetch` + `Fusion.RRF`, never manual score combining)
**Research flag:** Standard patterns. Qdrant hybrid search API is well-documented. Skip research phase.

### Phase 4: Text Search and Query Pipeline
**Rationale:** With indexed data in Qdrant, the query service can be built and tested end-to-end. Non-streaming first to verify correctness, streaming added once the pipeline is confirmed correct.
**Delivers:** `QueryService`, `Reranker` (CrossEncoder, top-20 candidates), `BM25SparseEmbedder`, relevance gate (threshold ~0.3, empirical), LLM generation via Ollama (sync then streaming), `/api/search` endpoint
**Addresses:** Hybrid search (vector + BM25 + reranking), real LLM answering, dual-perspective answers, relevance gate
**Avoids:** Reranker latency (cap candidates at 20, CPU fallback when GPU busy with Ollama), file-not-found at query time (nullable `FileContext` with graceful degradation and warning message)
**Research flag:** LLM context strategy (first/last-pages heuristic) needs empirical tuning. Plan integration test with PDF >100 pages before shipping.

### Phase 5: Frontend Wiring
**Rationale:** All real API endpoints now exist. Replace all stub data in existing SvelteKit components with real API calls. Highest number of small tasks but lowest architectural risk.
**Delivers:** Real search results in ResultsList/AnswerPanel, SSE streaming in DualAnswerLayout, FilterPanel wired to sources, DirectoryManager page, IndexStatus polling, local file opener button
**Addresses:** Frontend directory manager, local file opener, stub removal
**Avoids:** Missing edge cases — contract test every component before stub removal.
**Research flag:** Standard patterns. Skip research phase.

### Phase 6: Image and Video Pipeline
**Rationale:** Additive on top of Phase 3 — adds new Qdrant collection (`image_clips`) and new indexer branches. Can be developed in parallel with Phase 5.
**Delivers:** `ClipProvider` (open_clip ViT-B/32), `VideoFrameExtractor` (PyAV, ffmpeg seek-based), `image_clips` Qdrant collection, image search in `/api/search`, thumbnail serving, image similarity search
**Addresses:** CLIP image semantic search, video keyframe extraction, image similarity search, OCR for embedded images from documents
**Avoids:** CLIP model size (ViT-B/32 only), video frame RAM explosion (ffmpeg seek via PyAV, never decode-all-frames loop)
**Research flag:** Jetson CLIP wheel availability against target JetPack version — phase-level research item for `compose.jetson.yml`. Fallback: skip CLIP on Xavier, index images as OCR-only.

### Phase 7: Face Pipeline
**Rationale:** Depends on Phase 6 (image infrastructure). Highest complexity phase — three sub-systems (detection, clustering/tagging UI, face-based search). Clustering quality requires tuning on real photo samples before shipping.
**Delivers:** `FaceDetector` (InsightFace + ArcFace), `faces` Qdrant collection, SQLite `faces` table, clustering (KMeans/DBSCAN), name tagging Svelte page, `/api/faces/search` and `/api/faces/{id}/name`
**Addresses:** Face detection and embedding, face clustering, name tagging, face-based search
**Avoids:** InsightFace model version drift (pin bundle hash, store in collection metadata, startup hash check)
**Research flag:** InsightFace ONNX on Jetson ARM64 needs verification — known community issues with GPU path. Confirm CPU-only `onnxruntime` + `buffalo_sc` as the Jetson path before committing to GPU inference.

### Phase 8: SSH Source Connector
**Rationale:** Additive connector that plugs into the existing `SourceConnector` Protocol from Phase 3. Can run in parallel with Phases 6-7. Main complexity is cache manifest management for renamed/deleted remote files.
**Delivers:** `SSHSourceConnector` (paramiko SFTP), SSH source CRUD in `/api/sources`, SSH config in `sources` SQLite table, local cache management, per-path indexing wired to SSH sources
**Addresses:** SSH/SFTP remote source connector, remote file search
**Avoids:** Cache staleness on rename — detect by mtime + size change combined.
**Research flag:** Standard patterns. Skip research phase.

### Phase 9: Multi-User Groups and Admin UI
**Rationale:** Schema is already in place from Phase 1. This phase wires group-visibility enforcement into the query layer and builds the admin UI. Can run in parallel with Phases 6-8.
**Delivers:** Groups CRUD (`/api/groups`, `/api/users`), source_groups visibility enforcement in QueryService, admin UI (user/group/path CRUD), JWT payload extended with `group_ids`
**Addresses:** Group-based access control, admin interface, path scoping on all search queries
**Avoids:** Permission check forgetting (base class pattern from Phase 1 makes omission a compile-time error, not a runtime surprise)
**Research flag:** Standard patterns. Skip research phase.

### Phase Ordering Rationale

- Phase 1 mandatory first: `source_id` FK backfill and auth breaking change affect every other phase
- Phase 2 before Phase 3: extraction quality problems are cheapest to fix in isolation before data flows into Qdrant
- Phase 4 before Phase 5: frontend needs real endpoints — stub removal requires the full query pipeline to be functional
- Phases 6, 7, 8, 9 run in parallel after Phase 3: they are additive retrieval paths that share the Phase 1 schema foundation
- Phase 7 after Phase 6: InsightFace infrastructure reuses the image loading and Qdrant collection patterns from Phase 6

### Research Flags

Phases needing deeper research during planning:
- **Phase 2 / 6 (Jetson Dockerfile):** Surya and CLIP require PyTorch from NVIDIA L4T index. Exact JetPack version URL must match board firmware. Research the exact `pip install --extra-index-url` URL when writing `compose.jetson.yml`. Use `cat /etc/nv_tegra_release` on board to get version.
- **Phase 7 (InsightFace on ARM64):** `onnxruntime-gpu` has no ARM64 PyPI wheel. Community reports of build failures with TensorRT. Verify `onnxruntime` (CPU) + `buffalo_sc` model as the confirmed Jetson path before committing to GPU inference path.
- **Phase 4 (LLM context strategy):** The first/last-pages heuristic is established pattern but needs empirical tuning against PersonalSearch's actual document types. Plan integration test with a PDF >100 pages before shipping.

Phases with standard patterns (skip research phase):
- **Phase 1:** Alembic migration + SQLAlchemy ORM — well-documented, established patterns
- **Phase 3:** Qdrant hybrid search with `Prefetch` + `Fusion.RRF` — official Qdrant documentation is comprehensive
- **Phase 5:** SvelteKit SSE consumption and 2-second polling — standard frontend patterns
- **Phase 8:** Paramiko SFTP — battle-tested library, clear documentation
- **Phase 9:** FastAPI CRUD endpoints + JWT payload extension — established patterns

## Confidence Assessment

| Area | Confidence | Notes |
|------|------------|-------|
| Stack | HIGH | All versions verified against PyPI/GitHub as of 2026-03-11. Existing pyproject.toml read to avoid conflicts. ARM64 wheel availability confirmed per-library. |
| Features | HIGH | Pipeline patterns verified via NVIDIA, Qdrant, sentence-transformers, Roboflow docs. UX patterns (cluster-and-confirm face tagging) verified against Google Photos, Apple Photos, Peakto. MEDIUM for exact threshold values (0.3 relevance gate) — empirical starting point only. |
| Architecture | HIGH | Based on direct code inspection of v1.0 codebase. Component boundaries match existing provider Protocol patterns. Data flow verified against Qdrant hybrid search documentation. |
| Pitfalls | HIGH | Critical pitfalls verified against library documentation and GitHub issues (PyMuPDF #881, Surya README VRAM numbers, Qdrant `Modifier.IDF` docs). MEDIUM for Jetson-specific claims — limited community reports for exact JetPack + library combinations. |

**Overall confidence:** HIGH

### Gaps to Address

- **Jetson Xavier JetPack version:** The L4T PyTorch index URL (`jp/v512`) must match the actual board's JetPack version. Unknown until the board is provisioned. Research required when writing `compose.jetson.yml`.
- **Relevance gate threshold (0.3):** Starting value drawn from common practice, not benchmarked against PersonalSearch's document types. Expect tuning after Phase 4 with real indexed data.
- **InsightFace bundle version pinning:** The mechanism for pinning the `buffalo_l` model hash is not in InsightFace's public API. A custom model hash verification step may need to be built — scope during Phase 7 planning.
- **CLIP + Surya sequential loading on Xavier:** The 16 GB shared memory ceiling means both models cannot be resident simultaneously. The indexer must explicitly unload one before loading the other. Extend `app/hardware.py` to handle this scheduling concern.

## Sources

### Primary (HIGH confidence)
- Direct v1.0 code inspection: `backend/app/` — component boundaries, existing provider protocols, auth system
- [Qdrant hybrid search documentation](https://qdrant.tech/articles/hybrid-search/) — `Prefetch` + `Fusion.RRF` pattern, `Modifier.IDF` requirement
- [surya-ocr PyPI](https://pypi.org/project/surya-ocr/) + [Surya on NVIDIA Jetson — Roboflow](https://roboflow.com/model/surya) — batch size defaults, ARM64 support confirmation
- [pymupdf4llm PyPI](https://pypi.org/project/pymupdf4llm/) — memory leak behavior, CMAP handling, embedded image extraction
- [open-clip-torch PyPI](https://pypi.org/project/open-clip-torch/) — ViT-B/32 VRAM budget, maintained status vs openai/CLIP
- [insightface PyPI](https://pypi.org/project/insightface/) + [ONNX Runtime ARM64](https://onnxruntime.ai/docs/install/) — ONNX backend, ARM64 wheel availability
- [MS MARCO Cross-Encoders — sbert.net](https://www.sbert.net/docs/pretrained-models/ce-msmarco.html) — MiniLM-L6-v2 model size and accuracy

### Secondary (MEDIUM confidence)
- [Long Context RAG Performance — Databricks Blog](https://www.databricks.com/blog/long-context-rag-performance-llms) — first/last pages heuristic rationale
- [Hybrid Search Reranking benchmarks — Superlinked VectorHub](https://superlinked.com/vectorhub/articles/optimizing-rag-with-hybrid-search-reranking) — MRR@5 76.46% with reranking vs 62.19% BM25 alone
- [ArcFace on Jetson Nano — Medium](https://medium.com/@penolove15/face-recognition-with-arcface-on-nvidia-jetson-nano-e1d1e3c332e) — InsightFace CPU mode on ARM64
- [ONNX Runtime on Jetson Xavier — NVIDIA Forums](https://forums.developer.nvidia.com/t/install-onnxruntime-on-jetson-xavier-nx/184584) — GPU wheel unavailability confirmed

### Tertiary (LOW confidence — validate during implementation)
- Relevance gate threshold 0.3 — common practice starting point, not benchmarked against this dataset
- CLIP and Surya sequential loading on Xavier — inferred from 16 GB shared memory ceiling and per-model VRAM estimates; not tested on target hardware

---
*Research completed: 2026-03-11*
*Ready for roadmap: yes*
