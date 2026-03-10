# Technology Stack

**Project:** PersonalSearch v2.0
**Researched:** 2026-03-11
**Scope:** NEW dependencies only for v2.0 features. The v1.0 stack (FastAPI, SvelteKit 5, SQLite/SQLAlchemy 2.0, Qdrant, Ollama, Docker Compose, uv, JWT auth) is already validated and not re-researched here.
**Verification:** All versions confirmed via WebSearch against PyPI/GitHub release pages as of 2026-03-11. The existing `backend/pyproject.toml` was read to avoid duplicating already-pinned deps.

---

## Already In pyproject.toml — Do Not Re-Add

Read from `backend/pyproject.toml` before writing this file:

| Library | Current Pin | Notes |
|---------|-------------|-------|
| `qdrant-client` | `>=1.17.0` | Latest (1.17.0, Feb 2026). Native BM25 sparse vectors since 1.15.2 — no extra BM25 lib needed |
| `sentence-transformers` | `>=5.2.3` | Latest is 5.1.2 (Feb 2026). CrossEncoder built-in — no extra reranking dep needed |
| `pwdlib[argon2]` | `>=0.3.0` | Argon2id already wired. Multi-user auth upgrade is a code change, not a dep add |
| `fastapi[standard]` | `>=0.135.0` | Already in |
| `sqlalchemy` | `>=2.0.40` | Already in |
| `ollama` | `>=0.6.1` | Already in |

---

## New Dependencies: v2.0 Features

### 1. Text Extraction

#### PDF — `pymupdf` + `pymupdf4llm`

| Library | Version | Install |
|---------|---------|---------|
| `pymupdf` | `>=1.25.0` | `pip install pymupdf` |
| `pymupdf4llm` | `>=0.0.17` | `pip install pymupdf4llm` |

**Why PyMuPDF over alternatives:**
PyMuPDF processes a PDF in ~42ms; pdfminer.six takes ~2.5s — an order of magnitude faster. `pymupdf4llm` layers on top with Markdown output, image extraction (`write_images=True`), and table detection — exactly what "embedded images extracted independently" requires. Both have manylinux ARM64 wheels on PyPI; no system lib compilation on Jetson Xavier.

- `pdfplumber`: Good for table-heavy PDFs but no image extraction; slower. Skip.
- `pypdf`: No image extraction, no layout preservation. Skip.
- `pdfminer.six`: 60x slower than PyMuPDF. Skip.

**Embedded image flow:** `pymupdf4llm.to_markdown(doc, write_images=True)` yields Markdown with image file references. Those images feed the Surya OCR + CLIP pipeline as independent files.

#### DOCX — `python-docx`

| Library | Version | Install |
|---------|---------|---------|
| `python-docx` | `>=1.1.2` | `pip install python-docx` |

De facto standard. Exposes paragraphs, tables, embedded images via `Run.element`. Pure Python — no ARM64 issues. No meaningful alternative exists.

#### XLSX — `openpyxl`

| Library | Version | Install |
|---------|---------|---------|
| `openpyxl` | `>=3.1.5` | `pip install openpyxl` |

Standard for `.xlsx` since Excel 2010. Row-level iteration as tuples. Pure Python — no ARM64 issues. `xlrd` only supports legacy `.xls`; skip.

#### PPTX — `python-pptx`

| Library | Version | Install |
|---------|---------|---------|
| `python-pptx` | `>=1.0.2` | `pip install python-pptx` |

Only maintained Python library for `.pptx`. Exposes `slide.shapes` for text and images. Pure Python — no ARM64 issues.

#### Plain text / code / markdown

No new dependency. Read with Python `open()`. Code files are chunked by language-aware rules (AST for Python via stdlib `ast`, regex for others). Markdown parsed as plain text with header-aware splitting.

---

### 2. OCR

#### Primary — `surya-ocr`

| Library | Version | Install |
|---------|---------|---------|
| `surya-ocr` | `>=0.14.0` | `pip install surya-ocr` |

Latest on PyPI: 0.17.x (Jan 2026). Pinning `>=0.14.0` accepts stable releases.

**Why Surya as primary:**
GPU-accelerated via PyTorch (CUDA on RTX 4070 Ti). Handles layout detection, reading order, and multi-column text — critical for scanned PDFs. 90+ languages. Roboflow documentation confirms Surya runs on NVIDIA Jetson hardware. Requires `torch>=2.1.2` (shared with CLIP — same PyTorch install).

**ARM64/Jetson Xavier constraint — CRITICAL:** Surya depends on PyTorch. On Jetson, PyTorch is NOT available from PyPI — it must come from NVIDIA's L4T index. The indexer Dockerfile for Jetson must install torch before surya-ocr:
```dockerfile
RUN pip install --extra-index-url \
    https://developer.download.nvidia.com/compute/redist/jp/v512 \
    torch torchvision
RUN pip install surya-ocr
```
The JetPack version number in the URL (`jp/v512` = JetPack 5.1.2) must match the actual JetPack version. This is a deployment flag — research required when writing the Jetson-specific Dockerfile.

Use `float16` inference mode on Jetson to reduce peak VRAM below the Xavier's shared memory ceiling.

#### Fallback — `pytesseract`

| Library | Version | Install |
|---------|---------|---------|
| `pytesseract` | `>=0.3.13` | `pip install pytesseract` |

System-level Tesseract installed via Dockerfile: `apt-get install -y tesseract-ocr`. CPU-only — guaranteed on all hardware. ARM64 binaries available via `apt` on all Debian/Ubuntu ARM64 variants including Jetson. The fallback triggers when Surya fails (OOM, import error) or when the deployment profile is `cpu`.

**Why not EasyOCR as fallback:** Pulls heavy GPU dependencies even for CPU-only inference; larger install footprint; not faster than Tesseract on CPU.

---

### 3. Image Semantic Embeddings (CLIP)

#### `open-clip-torch`

| Library | Version | Install |
|---------|---------|---------|
| `open-clip-torch` | `>=2.32.0` | `pip install open-clip-torch` |

Latest on PyPI: 2.32.0 (2025). No ARM64 compiled extensions beyond PyTorch — installs cleanly once torch is present.

**Why open-clip-torch over openai/CLIP:**
`openai/CLIP` is effectively unmaintained (last substantial commit 2021). `open-clip-torch` is the community-maintained successor with more model variants, active releases, and a compatible `model.encode_image()` / `model.encode_text()` interface.

**Recommended model:** `ViT-B-32` pretrained on `laion2b_s34b_b79k` — good quality/speed tradeoff. Fits 12GB VRAM alongside the text embedding model.

**ARM64/Jetson Xavier:** Same torch constraint as Surya. After installing L4T torch, `open-clip-torch` installs normally. Use `float16` mode. On Xavier (16GB shared memory), plan to run CLIP and Surya sequentially in the indexer — do not load both models simultaneously.

**Model cache:** Models download on first use to `~/.cache/clip`. Mount a Docker volume to persist across container restarts. Add `CLIP_CACHE_DIR` env var pointing to the shared model cache volume.

---

### 4. Video Key-Frame Extraction

#### `av` (PyAV)

| Library | Version | Install |
|---------|---------|---------|
| `av` | `>=14.0.0` | `pip install av` |

Latest on PyPI: 14.0.0 (2025). Manylinux ARM64 wheels available — installs without compiling FFmpeg from source on Jetson Xavier.

**Why PyAV over alternatives:**
- `opencv-python`: Can read video frames but has no codec-level keyframe access. Frame-by-frame read is slow for large video files; no direct `is_keyframe` flag.
- `ffmpeg-python` (PyPI): Thin subprocess wrapper that spawns a new process per extraction. Works but no Python-native frame objects; harder to integrate with CLIP pipeline.
- `katna`: Last commit 2021, abandoned.
- PyAV wraps FFmpeg's C libraries (`libavcodec`/`libavformat`) directly, giving access to `packet.is_keyframe` and returning Python frame objects ready for Pillow/numpy conversion. Zero process overhead.

**Frame extraction strategy:** Use `av.open(path)` + `container.decode(video=0)` with seek. Extract: first frame, last frame, frames at 1-minute intervals up to 10 minutes — minimum 3 frames. Convert each frame to PIL Image → pass to CLIP encoder.

---

### 5. Face Detection + Embedding

#### `insightface` + `onnxruntime-gpu`

| Library | Version | Install |
|---------|---------|---------|
| `insightface` | `>=0.7.3` | `pip install insightface` |
| `onnxruntime-gpu` | `>=1.20.0` | `pip install onnxruntime-gpu` (Windows/x86 Linux only) |

InsightFace 0.7.3 is the stable PyPI release. `FaceAnalysis` auto-downloads models (`buffalo_l` for quality, `buffalo_sc` for constrained hardware) and provides both RetinaFace detection and 512-D ArcFace embedding in one call.

**Why InsightFace:**
ONNX backend means identical inference path on CPU and GPU — one codebase for all hardware targets. Ships pre-trained models; no training required. `deepface` wraps InsightFace but adds 8+ unnecessary transitive deps; skip. `face_recognition` (dlib-based) is CPU-only, slower, and unmaintained; skip.

**ARM64/Jetson Xavier — HIGH RISK:**
`onnxruntime-gpu` does NOT publish ARM64 Linux wheels on PyPI. Options on Jetson:
1. Use `onnxruntime` (CPU-only) — acceptable because face indexing is an offline pipeline, not real-time. Use `buffalo_sc` (smaller model) for manageable CPU inference time.
2. Build `onnxruntime` from source with TensorRT — documented to fail for multiple Jetson Xavier users due to CMake and TRT version mismatches. Do not attempt without dedicated time budget.

**Recommended Jetson approach:** `onnxruntime` (CPU) + `insightface` with `buffalo_sc` model. Flag this as a phase-specific research item when implementing the Jetson Dockerfile.

**Face storage:** Store 512-D embeddings as BLOBs in SQLite `faces` table (not in Qdrant). Face dataset is small enough for brute-force cosine similarity via `numpy`. Qdrant is overkill for a face collection that tops out at ~10K embeddings.

---

### 6. Hybrid Search (BM25 + Cross-Encoder Reranking)

#### BM25 sparse vectors — native in `qdrant-client` (already installed)

No new library needed. Since Qdrant 1.15.2, the server natively computes BM25 IDF server-side. The existing `qdrant-client>=1.17.0` supports sparse vector collections via `SparseVectorParams(modifier=Modifier.IDF)`.

**Implementation:** Create Qdrant collection with both dense (CLIP/text) and sparse (BM25) vector fields. At index time, tokenize text and upsert sparse term-frequency vectors alongside dense embeddings. At query time, use `QueryRequest` with `prefetch` for both vector types, then `fusion=Fusion.RRF` (Reciprocal Rank Fusion). No separate keyword index service needed.

#### Optional BM25 library — `bm25s` (indexer-side debugging only)

| Library | Version | Install |
|---------|---------|---------|
| `bm25s` | `>=0.3.0` | `pip install bm25s` |

Latest: 0.3.0 (Feb 2026). Pure Python (numpy + scipy). No ARM64 issues. Use only as a debugging/offline validation tool — do not add as a primary search path. Qdrant native BM25 is the production path.

**Do not use `rank-bm25`:** Orders of magnitude slower than bm25s; not relevant when Qdrant handles BM25 server-side anyway.

#### Cross-Encoder Reranking — `sentence-transformers` (already in pyproject.toml)

No new dependency. `sentence-transformers>=5.2.3` is already installed. `CrossEncoder` is built-in.

**Model:** `cross-encoder/ms-marco-MiniLM-L6-v2` — 22MB, 6-layer MiniLM, well-tested on passage retrieval. Returns logits; load with `activation_fn=torch.nn.Sigmoid()` for 0-1 scores.

**Pipeline:** BM25+vector retrieval returns top-100 candidates; CrossEncoder scores each (query, passage) pair; return top-10 by score.

**Do not add:** `rerankers` (PyPI) — wraps sentence-transformers without benefit. `FlashRank` — adds a dep when CrossEncoder already ships with sentence-transformers.

---

### 7. SSH/SFTP Remote Source Connector

#### `paramiko`

| Library | Version | Install |
|---------|---------|---------|
| `paramiko` | `>=3.5.0` | `pip install paramiko` |

**Why paramiko over asyncssh:**
The indexer uses SQLAlchemy 2.0 **sync** engine — an established v1.0 decision. No async event loop exists in the indexer. `paramiko` is synchronous and matches the threading model perfectly. The indexer processes one SSH source sequentially per index run; `asyncssh`'s multi-host concurrency advantage is irrelevant here. Paramiko is battle-tested (500M+ monthly PyPI downloads) with well-understood failure modes.

ARM64: Pure Python with C accelerators via `bcrypt` and `cryptography` — both have ARM64 wheels.

**Do not use:**
- `pysftp`: Wraps paramiko but abandoned since 2019 with known bugs.
- `fabric`: Deployment tool, not a file transfer library.
- `asyncssh`: Async context conflicts with sync indexer.

---

### 8. Multi-User Auth Upgrade

**No new dependency.** `pwdlib[argon2]>=0.3.0` is already in `pyproject.toml`. The v1.0 decision to use plaintext passwords was flagged for revisit; the Argon2id library is already present. The upgrade is purely a code change in the auth service — swap plaintext comparison for `PasswordHash.check_password()`.

---

### 9. Local File Opener (Windows Explorer Integration)

**No new Python or npm dependency.** This is a Windows client-side feature.

**Implementation approach:** The backend returns `personalopen://open?path=C:\path\to\file` URI in search results. A lightweight Windows native helper (a `.reg` file registering the protocol + a small Python or AutoHotkey script) receives the invocation and calls:
```python
subprocess.Popen(['explorer.exe', '/select,', path])
```

The SvelteKit frontend renders results with `<a href="personalopen://...">Open in Explorer</a>` links. No browser extension, no WebSocket server.

**Why not `file://` URIs directly:** Modern browsers block navigation to `file://` URIs from `http://` origins by design (cross-origin security policy). A custom protocol handler is the standard workaround — documented on MDN and used by tools like VS Code and Markdown Monster.

**Do not build:** A browser extension (too much friction), a WebSocket-based file-opener relay server (unnecessary complexity).

---

### 10. Two-Pipeline Architecture

**No new framework dependency.** Both the indexer and query services are FastAPI applications sharing the same `uv` workspace packages. The split is architectural:

- `backend/app/indexer/` — heavy deps (Surya, CLIP, InsightFace, PyAV, document extractors); runs offline on schedule.
- `backend/app/query/` — light deps (qdrant-client, sentence-transformers CrossEncoder, Ollama); handles real-time requests.

Docker Compose `profiles` (already used in v1.0) separates the two services. No additional orchestration library needed.

---

## Full New Dependencies for `backend/pyproject.toml`

```toml
# Add to [project].dependencies:

# Text extraction
"pymupdf>=1.25.0",
"pymupdf4llm>=0.0.17",
"python-docx>=1.1.2",
"openpyxl>=3.1.5",
"python-pptx>=1.0.2",

# OCR
"surya-ocr>=0.14.0",
"pytesseract>=0.3.13",

# Image embeddings (CLIP)
"open-clip-torch>=2.32.0",

# Video key-frame extraction
"av>=14.0.0",

# Face detection + embedding
"insightface>=0.7.3",
"onnxruntime-gpu>=1.20.0",  # x86/Windows only — substitute on Jetson (see below)

# SSH/SFTP source connector
"paramiko>=3.5.0",

# BM25 (optional — for offline debugging only; Qdrant native BM25 is the prod path)
# "bm25s>=0.3.0",
```

**Jetson Xavier override** (compose.xavier.yml or separate pyproject for indexer):
```toml
# Replace onnxruntime-gpu with CPU-only variant
"onnxruntime>=1.20.0",
```

---

## Alternatives Considered and Rejected

| Feature | Rejected | Reason |
|---------|----------|--------|
| PDF extraction | `pdfplumber` | Slower than PyMuPDF; no image extraction |
| PDF extraction | `pypdf` | No image extraction, no layout preservation |
| PDF extraction | `pdfminer.six` | 60x slower than PyMuPDF |
| OCR primary | EasyOCR | Heavier deps; not GPU-optimized like Surya |
| OCR fallback | EasyOCR | Pulls GPU deps even for CPU-only mode |
| CLIP | `openai/CLIP` | Unmaintained since 2021 |
| Video frames | `opencv-python` | No codec-level keyframe access; slow frame-by-frame read |
| Video frames | `ffmpeg-python` | Subprocess wrapper; no Python frame objects |
| Video frames | `katna` | Abandoned (last commit 2021) |
| Face detection | `deepface` | 8+ extra transitive deps for InsightFace underneath |
| Face detection | `face_recognition` (dlib) | CPU-only, no GPU path, unmaintained |
| BM25 | `rank-bm25` | Orders of magnitude slower than bm25s; moot when Qdrant handles it natively |
| BM25 | `bm25s` as primary | Qdrant native BM25 sparse vectors is the correct architecture |
| Reranking | `rerankers` (PyPI) | Wraps sentence-transformers without adding value |
| Reranking | `FlashRank` | Redundant — CrossEncoder already in sentence-transformers |
| SSH | `asyncssh` | Async context conflicts with sync indexer SQLAlchemy engine |
| SSH | `pysftp` | Wraps paramiko; abandoned 2019 |
| SSH | `fabric` | Deployment tool, not a file transfer library |
| Auth | `argon2-cffi` direct | `pwdlib[argon2]` (already installed) wraps it with the right FastAPI integration |
| Orchestration | LangChain / LlamaIndex | 50+ transitive deps; existing Provider Protocols handle model swapping |
| Task queue | Celery + Redis | Overkill; indexer runs as a FastAPI endpoint on schedule |
| Keyword search | Elasticsearch | Qdrant native BM25 eliminates need for a separate keyword search service |

---

## ARM64 / Jetson Xavier Constraint Summary

| Library | ARM64 Wheels | Action Required |
|---------|-------------|-----------------|
| `pymupdf` | Yes — manylinux ARM64 | None |
| `pymupdf4llm` | Yes — pure Python | None |
| `python-docx` | Yes — pure Python | None |
| `openpyxl` | Yes — pure Python | None |
| `python-pptx` | Yes — pure Python | None |
| `surya-ocr` | Depends on L4T torch | Dockerfile: install torch from NVIDIA L4T index first |
| `pytesseract` | Yes — via `apt` | Dockerfile: `apt-get install -y tesseract-ocr` |
| `open-clip-torch` | Depends on L4T torch | Same as Surya — L4T torch must be installed first |
| `av` (PyAV) | Yes — manylinux ARM64 | None |
| `insightface` | Yes — pure Python/ONNX | Use `onnxruntime` (CPU) instead of `onnxruntime-gpu` |
| `onnxruntime-gpu` | No PyPI ARM64 wheel | Substitute: `onnxruntime` (CPU-only) on Jetson |
| `paramiko` | Yes — pure Python | None |
| `bm25s` | Yes — pure Python | None |

**PyTorch on Jetson — shared constraint for Surya and CLIP:**
```dockerfile
# Must be first in indexer Dockerfile for Jetson Xavier
RUN pip install --extra-index-url \
    https://developer.download.nvidia.com/compute/redist/jp/v512 \
    torch torchvision
# JetPack version in URL (v512 = JetPack 5.1.2) must match actual board JetPack version
# Research exact URL when writing the Jetson Dockerfile — this is a phase-level research flag
```

On Xavier, load CLIP and Surya sequentially in the indexer (not simultaneously) to stay within the 16GB shared memory ceiling.

---

## What NOT to Add (Over-Engineering Traps)

- **LangChain / LlamaIndex** — existing `@runtime_checkable` Provider Protocols already handle model swapping; adding an orchestration framework adds 50+ transitive deps with zero benefit
- **Celery + Redis** — the offline indexer runs as a scheduled FastAPI endpoint; a task queue adds ops complexity without benefit at personal scale
- **Elasticsearch / OpenSearch** — Qdrant native BM25 sparse vectors eliminate need for a separate keyword search service
- **MinIO / S3-compatible storage** — files are referenced by path, not stored in object storage; the "path + metadata only" decision is already established
- **Weaviate / Pinecone / Chroma** — Qdrant is validated and deployed; no reason to evaluate alternatives
- **`transformers` (HuggingFace) as top-level dep** — `sentence-transformers` and `open-clip-torch` both wrap it internally; do not add directly
- **Pydantic-AI / instructor** — structured LLM output not needed; Ollama's JSON mode suffices for the relevance gate
- **`unstructured`** — cloud-first despite open-source option; adds 20+ transitive deps; PyMuPDF + python-docx + python-pptx + openpyxl covers all formats with less overhead

---

## Sources

- [Best Python PDF to Text Libraries 2026 — Unstract](https://unstract.com/blog/evaluating-python-pdf-to-text-libraries/)
- [7 Python PDF Extractors Tested 2025 — Medium](https://onlyoneaman.medium.com/i-tested-7-python-pdf-extractors-so-you-dont-have-to-2025-edition-c88013922257)
- [pymupdf4llm PyPI](https://pypi.org/project/pymupdf4llm/)
- [Using pymupdf4llm: Image Descriptions — Medium (Feb 2026)](https://medium.com/@martinkeywood/using-pymupdf4llm-from-simple-pdf-extraction-to-embedding-ai-generated-image-descriptions-b15d366f1dac)
- [surya-ocr PyPI](https://pypi.org/project/surya-ocr/)
- [surya-ocr GitHub — datalab-to](https://github.com/datalab-to/surya)
- [Surya on NVIDIA Jetson — Roboflow](https://roboflow.com/model/surya)
- [open-clip-torch PyPI](https://pypi.org/project/open-clip-torch/)
- [open-clip-torch GitHub — mlfoundations](https://github.com/mlfoundations/open_clip)
- [PyAV PyPI](https://pypi.org/project/av/)
- [PyAV GitHub — PyAV-Org](https://github.com/PyAV-Org/PyAV)
- [insightface PyPI](https://pypi.org/project/insightface/)
- [insightface GitHub — deepinsight](https://github.com/deepinsight/insightface)
- [ArcFace on Jetson Nano — Medium](https://medium.com/@penolove15/face-recognition-with-arcface-on-nvidia-jetson-nano-e1d1e3c332e)
- [onnxruntime on Jetson Xavier — NVIDIA Forums](https://forums.developer.nvidia.com/t/install-onnxruntime-on-jetson-xavier-nx/184584)
- [Qdrant Hybrid Search with Sparse Vectors](https://qdrant.tech/articles/hybrid-search/)
- [Qdrant BM42 — Qdrant](https://qdrant.tech/articles/bm42/)
- [Qdrant Hybrid Search + FastEmbed](https://qdrant.tech/documentation/tutorials-search-engineering/hybrid-search-fastembed/)
- [bm25s — HuggingFace Blog](https://huggingface.co/blog/xhluca/bm25s)
- [bm25s PyPI — v0.3.0 Feb 2026](https://pypi.org/project/bm25s/)
- [MS MARCO Cross-Encoders — sbert.net](https://www.sbert.net/docs/pretrained-models/ce-msmarco.html)
- [sentence-transformers v4.1.0 ONNX CrossEncoder](https://github.com/UKPLab/sentence-transformers/releases)
- [Paramiko vs AsyncSSH comparison](https://elegantnetwork.github.io/posts/comparing-ssh/)
- [paramiko PyPI](https://www.paramiko.org/)
- [asyncssh PyPI](https://pypi.org/project/asyncssh/)
- [pwdlib argon2 — FastAPI Users docs](https://fastapi-users.github.io/fastapi-users/latest/configuration/password-hash/)
- [argon2-cffi docs 25.1.0](https://argon2-cffi.readthedocs.io/)
- [Windows File Protocol Handler — GitHub](https://github.com/stewartcelani/open-file-protocol-handler)
- [qdrant-client releases — GitHub](https://github.com/qdrant/qdrant-client/releases)
