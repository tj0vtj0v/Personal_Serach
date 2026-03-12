# Phase 14: Image & Video Pipeline - Research

**Researched:** 2026-03-12
**Domain:** CLIP image embeddings, video keyframe extraction, multimodal Qdrant search
**Confidence:** HIGH

## Summary

Phase 14 wires CLIP semantic embeddings into the existing indexer pipeline for standalone image files and video keyframes, then exposes text-to-image and image-to-image search via new API endpoints and a minimal frontend image search page. The IndexerService already has stub comments at "Stages 4–5: CLIP/face" — this phase fills those stubs.

The core technical stack is clear and locked by prior phases: fastembed's `ImageEmbedding(model_name="Qdrant/clip-ViT-B-32-vision")` produces 512-dim vectors; `TextEmbedding(model_name="Qdrant/clip-ViT-B-32-text")` produces matching 512-dim text vectors in the **same embedding space**. Both feed into a dedicated `image_clips` Qdrant collection (separate from the existing `text_chunks` collection). OpenCV's `cv2.VideoCapture` handles keyframe extraction from video files without an external binary dependency.

**Primary recommendation:** Use fastembed for both image and text CLIP embeddings (ONNX-backed, no GPU PyTorch required for inference), a separate `image_clips` Qdrant collection with a single 512-dim cosine vector named `"clip"`, and OpenCV for video frame extraction by time position.

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| EXTR-06 | System generates CLIP semantic embeddings for all images (including images extracted from documents) | fastembed ImageEmbedding + new ImageExtractor dispatched for image MIME types + handling of `ExtractionResult.extracted_images` from PDFExtractor/OfficeExtractor |
| EXTR-07 | System extracts keyframes from video clips (min 3 frames; 1 frame/min for clips up to 10 min) | opencv-python cv2.VideoCapture with time-based seek; skip clips >10 min; embed each keyframe with CLIP |
| QURY-05 | User can search images by text description and get matching images via CLIP semantic search | new `/api/image-search` POST endpoint; TextEmbedding("Qdrant/clip-ViT-B-32-text") encodes query; search `image_clips` collection using `"clip"` vector |
| QURY-06 | User can find images visually similar to a query image (image-to-image CLIP search) | new `/api/image-search/similar` POST endpoint accepting `UploadFile`; ImageEmbedding encodes uploaded image; search `image_clips` collection |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| fastembed (already in qdrant-client[fastembed]) | bundled with qdrant-client>=1.17 | CLIP image + text embedding via ONNX | No PyTorch GPU required; ImageEmbedding + TextEmbedding in same package; Qdrant/clip-ViT-B-32-vision produces 512-dim vectors matching Qdrant/clip-ViT-B-32-text space |
| opencv-python | >=4.8 | Video duration check + time-based keyframe extraction | Pure Python cv2.VideoCapture; no ffmpeg binary needed; CAP_PROP_FPS / CAP_PROP_FRAME_COUNT give duration; set(cv2.CAP_PROP_POS_MSEC, ms) for time seek |
| Pillow (already pinned >=10.2,<11) | existing | Load image files for fastembed; convert cv2 numpy frames to PIL | Already in pyproject.toml; consistent with surya-ocr constraint |
| qdrant-client (already in deps) | >=1.17 | Store + query 512-dim CLIP vectors in `image_clips` collection | Already present; query_points() with named vector "clip" |
| FastAPI (already in deps) | existing | New image search router + UploadFile for image-to-image endpoint | `UploadFile` + `await file.read()` → bytes → PIL → fastembed |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| numpy | transitive via fastembed/opencv | Convert cv2 BGR frame array to RGB PIL Image | Always needed: `Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))` |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| fastembed ImageEmbedding (ONNX) | sentence-transformers SentenceTransformer("clip-ViT-B-32") + PIL | sentence-transformers API is more intuitive (accepts PIL directly), but adds PyTorch dependency overhead; fastembed is already present via qdrant-client[fastembed] |
| fastembed ImageEmbedding (ONNX) | open_clip.create_model_and_transforms() | open-clip requires explicit PyTorch + GPU setup; fastembed handles ONNX automatically |
| opencv-python | ffmpeg subprocess | ffmpeg binary required on PATH; opencv-python is a pure pip install with no binary dependency |
| Separate `image_clips` collection | Named vectors in `text_chunks` | Text chunks and image points have different payload schemas and query patterns; keeping them separate avoids cross-contamination and simplifies query logic |

**Installation (new deps only):**
```bash
pip install opencv-python
# fastembed, qdrant-client, Pillow, numpy already in pyproject.toml
```

## Architecture Patterns

### Recommended Project Structure
```
backend/app/
├── indexer/
│   ├── service.py          # Add CLIP stage (Stage 4) calling new clip_pipeline
│   ├── clip_pipeline.py    # NEW: CLIPPipeline (image embed + upsert to image_clips)
│   └── video.py            # NEW: VideoKeyframeExtractor
├── query/
│   ├── image_service.py    # NEW: ImageQueryService (text-to-image, image-to-image)
│   └── image_router.py     # NEW: /api/image-search endpoints
├── extraction/
│   └── image.py            # NEW: ImageExtractor (handle .jpg/.png/.webp/.gif/.tiff/.bmp)
│   └── dispatcher.py       # EXTEND: add image extensions to routing
└── alembic/versions/
    └── 0004_no_schema_change.md  # No new table needed — image vectors live in Qdrant only
```

### Pattern 1: Separate Qdrant Collection for Image Vectors

**What:** Create a dedicated `image_clips` Qdrant collection with a single 512-dim cosine named vector `"clip"`. All image and video keyframe CLIP embeddings upsert to this collection, never to `text_chunks`.

**When to use:** Always. The `text_chunks` collection uses hybrid dense+BM25 with different payload schema. Mixing modalities would break the existing query pipeline.

**Example:**
```python
# Source: Qdrant official docs + fastembed Supported Models page (dim=512 for clip-ViT-B-32-vision)
def _ensure_image_collection(client: QdrantClient) -> None:
    if not client.collection_exists("image_clips"):
        client.create_collection(
            collection_name="image_clips",
            vectors_config={
                "clip": VectorParams(size=512, distance=Distance.COSINE)
            },
        )

# Payload schema for each image_clips point:
# {
#   "file_id": int,          # DB File.id (the image file or the video file)
#   "source_id": int,        # for access control via PermissionFilteredQuery
#   "file_path": str,        # absolute path to image or video file
#   "mime_type": str,        # e.g. "image/jpeg", "video/mp4"
#   "frame_index": int,      # 0 for standalone images; frame number for video keyframes
#   "frame_time_sec": float | None,  # seconds into video; None for non-video images
# }
```

### Pattern 2: fastembed ImageEmbedding + TextEmbedding for Cross-Modal Search

**What:** Both image and text CLIP encoders from fastembed produce vectors in the same 512-dim space. To search images by text query, embed the text with `TextEmbedding("Qdrant/clip-ViT-B-32-text")` then query the `"clip"` vector in `image_clips`.

**When to use:** For QURY-05 (text-to-image) and QURY-06 (image-to-image).

**Example:**
```python
# Source: qdrant.github.io/fastembed/examples/Image_Embedding/ + aidoczh.com multimodal docs
from fastembed import ImageEmbedding, TextEmbedding

# At module level (singletons, load once)
_IMAGE_MODEL = ImageEmbedding(model_name="Qdrant/clip-ViT-B-32-vision")
_TEXT_MODEL = TextEmbedding(model_name="Qdrant/clip-ViT-B-32-text")

# Embed an image file path:
image_vec = list(_IMAGE_MODEL.embed(["path/to/image.jpg"]))[0]  # numpy array, shape (512,)

# Embed a text query — result is in the same space as image vectors:
text_vec = list(_TEXT_MODEL.embed(["sunset over mountains"]))[0]  # numpy array, shape (512,)

# Search image_clips with text vector (text-to-image):
results = client.query_points(
    collection_name="image_clips",
    query=text_vec.tolist(),
    using="clip",
    limit=20,
    with_payload=True,
)
```

### Pattern 3: OpenCV Time-Based Keyframe Extraction

**What:** For each video file, read FPS and total frames to compute duration. If duration > 600s (10 min), skip. Otherwise extract: min(3, duration_in_minutes) guaranteed frames via linspace, then 1 frame per minute.

**When to use:** EXTR-07 — applied to all video MIME types in the indexer pipeline.

**Example:**
```python
# Source: OpenCV documentation + geeksforgeeks.org CAP_PROP_FPS / CAP_PROP_FRAME_COUNT
import cv2
import math
from PIL import Image
import numpy as np

VIDEO_MAX_SECONDS = 600  # 10 minutes (REQUIREMENTS.md Out of Scope)
VIDEO_FRAME_INTERVAL_SEC = 60  # 1 frame per minute

def extract_keyframes(video_path: str) -> list[Image.Image]:
    """Extract keyframes per EXTR-07: min 3 frames, 1/min, max 10 min clip."""
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return []

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration_sec = total_frames / fps if fps > 0 else 0

    if duration_sec > VIDEO_MAX_SECONDS:
        cap.release()
        return []  # Skip clips longer than 10 minutes

    # Compute target timestamps: max(3, floor(duration_sec/60)) timestamps
    n_frames = max(3, math.floor(duration_sec / VIDEO_FRAME_INTERVAL_SEC))
    timestamps = [i * (duration_sec / (n_frames - 1)) for i in range(n_frames)] if n_frames > 1 else [0]

    frames = []
    for ts in timestamps:
        cap.set(cv2.CAP_PROP_POS_MSEC, ts * 1000)
        ret, frame = cap.read()
        if ret:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frames.append(Image.fromarray(rgb))
    cap.release()
    return frames
```

### Pattern 4: FastAPI UploadFile for Image-to-Image Search

**What:** Accept a multipart file upload, read bytes, convert to PIL Image (in-memory, no disk write), embed with ImageEmbedding, query Qdrant.

**When to use:** QURY-06 — the image similarity search endpoint.

**Example:**
```python
# Source: FastAPI official docs — https://fastapi.tiangolo.com/tutorial/request-files/
from fastapi import APIRouter, UploadFile, File
from PIL import Image
import io

@router.post("/image-search/similar")
async def image_similar_search(
    file: UploadFile = File(...),
    pfq: Annotated[PermissionFilteredQuery, Depends()],
    limit: int = 20,
) -> list[ImageSearchResult]:
    data = await file.read()
    pil_img = Image.open(io.BytesIO(data)).convert("RGB")
    # Save to temp path for fastembed (accepts file paths, not PIL directly)
    import tempfile, os
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
        pil_img.save(tmp.name)
        tmp_path = tmp.name
    try:
        vec = list(_IMAGE_MODEL.embed([tmp_path]))[0]
    finally:
        os.unlink(tmp_path)
    # ... query Qdrant with vec
```

**Note on fastembed input:** Based on the official fastembed docs, `ImageEmbedding.embed()` accepts **file path strings**, not PIL objects directly. For image-to-image search with uploaded bytes, save to a temp file first (shown above). This is a known friction point.

### Pattern 5: Wiring into IndexerService

**What:** The existing `IndexerService._process_file()` has a comment `# Stages 4–5: CLIP/face — pass-through stubs (Phases 14–15)`. Phase 14 replaces the stub with a call to `CLIPPipeline` for image files and a call to `VideoKeyframeExtractor` for video files.

**Example:**
```python
# In IndexerService._process_file(), after extraction, before chunking:

# Stage 4: CLIP embedding (Phase 14)
if result.mime_type and result.mime_type.startswith("image/"):
    # Standalone image file — embed the file directly
    self._clip.upsert_image(
        file_id=file_record.id,
        source_id=source_id,
        file_path=str(file_path),
        mime_type=result.mime_type,
        frame_index=0,
        frame_time_sec=None,
    )
elif result.mime_type and result.mime_type.startswith("video/"):
    # Video file — extract keyframes, embed each
    self._clip.upsert_video_keyframes(
        file_id=file_record.id,
        source_id=source_id,
        file_path=str(file_path),
        mime_type=result.mime_type,
    )

# Also handle extracted_images from PDFs / Office docs:
for img_item in result.extracted_images:
    self._clip.upsert_extracted_image(
        file_id=file_record.id,
        source_id=source_id,
        parent_file_path=str(file_path),
        img_item=img_item,
    )
```

### Anti-Patterns to Avoid
- **Loading ImageEmbedding per request:** fastembed downloads the ONNX model on first use (~340 MB). Load once at module/startup level and reuse as a singleton.
- **Using fastembed PIL input assumption:** fastembed's `ImageEmbedding.embed()` accepts file path strings only. Passing PIL objects will fail. Use temp files for in-memory images.
- **Storing image vectors in `text_chunks`:** The BM25 sparse vector is mandatory in `text_chunks` and images have no text to BM25-embed. Use separate `image_clips` collection.
- **Processing video clips > 10 min:** REQUIREMENTS.md explicitly excludes these. Check duration first and return empty frames list early.
- **Embedding `extracted_images` (ImageItem) without temp file:** ImageItem carries raw bytes. Write to a NamedTemporaryFile before calling fastembed.
- **Image files returning `error` from ExtractorDispatcher:** The dispatcher currently returns error for image extensions. It must be extended to handle image MIME types (or a new ImageExtractor must handle them).

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| CLIP model inference | Custom PyTorch model loading + preprocessing | fastembed ImageEmbedding / TextEmbedding | Handles ONNX download, preprocessing (resize to 224x224, normalize), batching — identical to sentence-transformers clip-ViT-B-32 output space |
| Video frame timestamp calculation | Manual ffprobe parsing | cv2.VideoCapture + CAP_PROP_FPS + CAP_PROP_FRAME_COUNT | Gives duration and seek in pure Python; no binary dependency |
| Image format detection | Magic bytes parsing | PIL Image.open() + .format attribute | Pillow handles JPEG, PNG, GIF, BMP, TIFF, WebP, TIFF natively |
| Cosine similarity for image search | Manual dot-product | Qdrant Distance.COSINE at collection creation | Already normalized by CLIP; Qdrant does ANN search in milliseconds |
| Deterministic image point IDs | Random UUIDs | uuid5(NAMESPACE_URL, f"{file_id}:img:{frame_index}") | Same pattern as text chunk IDs — enables idempotent upsert |

**Key insight:** The CLIP embedding and search stack is nearly identical to the text pipeline that already exists. The main difference is the collection name, vector name, and the image vs. text encoder models.

## Common Pitfalls

### Pitfall 1: fastembed ImageEmbedding model size on first load
**What goes wrong:** First call to `ImageEmbedding("Qdrant/clip-ViT-B-32-vision")` downloads ~340 MB ONNX weights to `~/.cache/fastembed/`. In production this is fine (one-time), but in tests it causes slow or failing tests if network is unavailable.
**Why it happens:** fastembed downloads models lazily on first instantiation.
**How to avoid:** Mock `_IMAGE_MODEL.embed()` in unit tests (same pattern as MockEmbedPipeline in indexer tests). Use a module-level singleton initialized at app startup, not per-request.
**Warning signs:** Tests that pass locally fail in CI with network-restricted environments.

### Pitfall 2: fastembed TextEmbedding for CLIP text requires "Qdrant/clip-ViT-B-32-text"
**What goes wrong:** Using the existing text embedding model (`nomic-ai/nomic-embed-text-v1.5`, 768-dim) to encode a search query, then querying the 512-dim `image_clips` collection. The dimensions don't match and Qdrant returns an error.
**Why it happens:** Text and image CLIP encoders must be the same CLIP variant to share an embedding space. The existing 768-dim text embedder is for `text_chunks`, not for image search.
**How to avoid:** `ImageQueryService` must use a SEPARATE `TextEmbedding("Qdrant/clip-ViT-B-32-text")` instance dedicated to image search.
**Warning signs:** Qdrant returns 400 or dimension mismatch error on image search queries.

### Pitfall 3: Video files rejected by ExtractorDispatcher
**What goes wrong:** `.mp4`, `.avi`, `.mov`, `.mkv` files hit the "Unsupported file type" fallback in dispatcher, never processed for CLIP.
**Why it happens:** Video extensions are not in any existing dispatcher branch.
**How to avoid:** Either extend dispatcher to return an `ExtractionResult` with `mime_type="video/mp4"` and empty chunks (so IndexerService knows it's a video file), or detect video/image MIME types in IndexerService before calling dispatcher.
**Warning signs:** Video files silently have no CLIP embeddings after indexing.

### Pitfall 4: cv2.CAP_PROP_FRAME_COUNT unreliable for some codecs
**What goes wrong:** Some video codecs return 0 or -1 for CAP_PROP_FRAME_COUNT, causing division-by-zero or zero-frame extractions.
**Why it happens:** OpenCV's frame count property depends on codec metadata headers, which some encoders omit.
**How to avoid:** Guard with `if total_frames <= 0: total_frames = int(fps * 60)` (assume 1-minute fallback) or use CAP_PROP_POS_AVI_RATIO=1.0 + CAP_PROP_POS_MSEC to measure actual duration. Always guard: `if fps <= 0: fps = 30.0`.
**Warning signs:** Zero keyframes extracted from valid video files.

### Pitfall 5: VRAM contention with Surya OCR
**What goes wrong:** Surya OCR runs on GPU. If CLIPPipeline uses GPU PyTorch at the same time, both fight for the 12 GB VRAM on the 4070 Ti.
**Why it happens:** fastembed uses ONNX Runtime (CPU by default) — not a GPU process. This pitfall is already mitigated by the ONNX choice.
**How to avoid:** Confirm fastembed runs CPU-only ONNX. STATE.md decision: "CLIP model: ViT-B/32 only (0.9 GB fp16)" refers to the model size, not GPU assignment. fastembed's ONNX runtime does NOT use GPU VRAM by default.
**Warning signs:** OOM errors during indexing. Would only happen if ONNX GPU execution provider is explicitly enabled.

### Pitfall 6: `extracted_images` from PDFExtractor contain raw bytes in memory
**What goes wrong:** `ImageItem.data` holds JPEG/PNG bytes in memory (extracted from PDF page images). Calling fastembed on them requires a file path, not bytes.
**Why it happens:** fastembed `ImageEmbedding.embed()` accepts path strings only.
**How to avoid:** Write `ImageItem.data` to `tempfile.NamedTemporaryFile(suffix=f".{img_item.ext}", delete=False)`, embed, then unlink. Use try/finally to ensure cleanup.
**Warning signs:** AttributeError or empty embeddings when processing PDF-embedded images.

### Pitfall 7: Image search results need file path for serving images to the UI
**What goes wrong:** The search API returns file paths, but the UI cannot render `file://` paths as `<img src>` in a browser for security reasons (ResultCard already avoids `file://` hrefs).
**Why it happens:** Browser security policy blocks direct `file://` image loading from a web page.
**How to avoid:** Add a new `GET /api/image/serve?path=...` endpoint that reads the file from disk and returns it with correct Content-Type. The frontend uses `/api/image/serve?path=...` as the `<img src>` URL. This endpoint must check user permissions (PermissionFilteredQuery or at minimum require authentication cookie).
**Warning signs:** Broken image icons in the UI for image search results.

## Code Examples

Verified patterns from official sources:

### CLIPPipeline skeleton
```python
# Pattern derived from EmbedPipeline (Phase 12) + fastembed ImageEmbedding docs
import uuid
import tempfile
import os
from pathlib import Path
from fastembed import ImageEmbedding
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

IMAGE_COLLECTION = "image_clips"
CLIP_DIM = 512  # Qdrant/clip-ViT-B-32-vision output dim (verified: fastembed supported models page)

class CLIPPipeline:
    def __init__(self, qdrant_client: QdrantClient) -> None:
        self._client = qdrant_client
        self._model = ImageEmbedding(model_name="Qdrant/clip-ViT-B-32-vision")
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        if not self._client.collection_exists(IMAGE_COLLECTION):
            self._client.create_collection(
                collection_name=IMAGE_COLLECTION,
                vectors_config={"clip": VectorParams(size=CLIP_DIM, distance=Distance.COSINE)},
            )

    def _embed_path(self, path: str) -> list[float]:
        return list(self._model.embed([path]))[0].tolist()

    def _embed_bytes(self, data: bytes, ext: str) -> list[float]:
        with tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False) as tmp:
            tmp.write(data)
            tmp_path = tmp.name
        try:
            return self._embed_path(tmp_path)
        finally:
            os.unlink(tmp_path)

    def upsert_image(self, file_id: int, source_id: int, file_path: str,
                     mime_type: str, frame_index: int = 0,
                     frame_time_sec: float | None = None) -> str:
        point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{file_id}:img:{frame_index}"))
        vec = self._embed_path(file_path)
        self._client.upsert(
            collection_name=IMAGE_COLLECTION,
            points=[PointStruct(
                id=point_id,
                vector={"clip": vec},
                payload={
                    "file_id": file_id,
                    "source_id": source_id,
                    "file_path": file_path,
                    "mime_type": mime_type,
                    "frame_index": frame_index,
                    "frame_time_sec": frame_time_sec,
                },
            )],
        )
        return point_id
```

### ImageQueryService text-to-image search
```python
# Source: aidoczh.com multimodal search fastembed docs + qdrant search API
from fastembed import TextEmbedding
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchAny

CLIP_TEXT_MODEL = "Qdrant/clip-ViT-B-32-text"

class ImageQueryService:
    def __init__(self, qdrant_client: QdrantClient) -> None:
        self._client = qdrant_client
        self._text_model = TextEmbedding(model_name=CLIP_TEXT_MODEL)
        # _image_model loaded separately for image-to-image

    def search_by_text(self, query: str, allowed_source_ids: list[int], limit: int = 20):
        text_vec = list(self._text_model.embed([query]))[0].tolist()
        payload_filter = None
        if allowed_source_ids:
            payload_filter = Filter(must=[
                FieldCondition(key="source_id", match=MatchAny(any=allowed_source_ids))
            ])
        return self._client.query_points(
            collection_name="image_clips",
            query=text_vec,
            using="clip",
            limit=limit,
            query_filter=payload_filter,
            with_payload=True,
        )
```

### Deterministic point ID pattern for images
```python
# Same uuid5 pattern as EmbedPipeline (Phase 12 decision — idempotent upsert)
import uuid
point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{file_id}:img:{frame_index}"))
# For video keyframes: f"{file_id}:vid:{frame_index}"
# For extracted images: f"{file_id}:ext:{img_item.source_page}:{img_item.source_shape}"
```

### Video keyframe extraction (minimal)
```python
# Source: geeksforgeeks.org OpenCV CAP_PROP_FPS / CAP_PROP_POS_MSEC
import cv2, math
from PIL import Image
import numpy as np

def extract_keyframes(path: str, max_sec: int = 600) -> list[tuple[Image.Image, float]]:
    """Returns list of (PIL_image, timestamp_sec). Empty if video > max_sec."""
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        return []
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    dur = total / fps if fps > 0 else 0.0
    if dur > max_sec or dur <= 0:
        cap.release()
        return []
    n = max(3, math.floor(dur / 60))
    times = [i * dur / (n - 1) for i in range(n)] if n > 1 else [0.0]
    frames = []
    for t in times:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, frame = cap.read()
        if ok:
            img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            frames.append((img, t))
    cap.release()
    return frames
```

### FastAPI UploadFile image receive
```python
# Source: https://fastapi.tiangolo.com/tutorial/request-files/
from fastapi import UploadFile, File
from PIL import Image
import io

@router.post("/image-search/similar")
async def image_similar(
    file: UploadFile = File(...),
    pfq: Annotated[PermissionFilteredQuery, Depends()],
):
    data = await file.read()
    # Validate it's actually an image
    pil = Image.open(io.BytesIO(data)).convert("RGB")
    # ... write to temp, embed, search
```

### Image file serve endpoint pattern
```python
# New endpoint needed because browsers block file:// image loads
@router.get("/image/serve")
def serve_image(path: str, _user=Depends(get_current_user)):
    """Serve an image file from disk. Requires auth cookie."""
    from fastapi.responses import FileResponse
    p = Path(path)
    if not p.exists() or not p.is_file():
        raise HTTPException(404)
    # Return with auto content-type from extension
    return FileResponse(str(p))
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| openai/CLIP PyTorch model + GPU | fastembed ImageEmbedding ONNX CPU | 2024 | No GPU needed for CLIP inference; fastembed bundles ONNX weights |
| Separate install of clip package | qdrant-client[fastembed] includes ImageEmbedding | qdrant-client 1.x | Zero additional deps beyond what Phase 12 already installed |
| ffmpeg binary for frame extraction | opencv-python cv2.VideoCapture | Longstanding | Pure pip install; no system binary required |
| sentence-transformers SentenceTransformer("clip-ViT-B-32") | fastembed TextEmbedding("Qdrant/clip-ViT-B-32-text") | 2024 | Both produce 512-dim CLIP embeddings in same space; fastembed is lighter |

**Deprecated/outdated:**
- openai/CLIP: still works but requires PyTorch + CUDA; not worth adding given fastembed
- Scene-change detection (TransNetV2): explicitly out of scope per REQUIREMENTS.md

## Open Questions

1. **fastembed PIL Image support vs. file path only**
   - What we know: Official docs show file paths. One issue in GitHub (#357) suggests some users expected PIL.
   - What's unclear: Whether a recent fastembed release added PIL Image input support.
   - Recommendation: Assume file paths only; implement temp file pattern for in-memory bytes. This is safe and documented.

2. **Image file extensions to support**
   - What we know: Pillow supports JPEG, PNG, BMP, TIFF, GIF, WebP. The dispatcher must list these extensions.
   - What's unclear: Whether GIF animated frames should be extracted like video (EXTR-07 says video explicitly; GIF is not mentioned).
   - Recommendation: Treat GIF as a single-frame image (embed frame 0 only via PIL). Do not apply the video keyframe logic to GIF. Document this decision.

3. **Video MIME type handling in ExtractorDispatcher**
   - What we know: Video files currently return "Unsupported file type" error from dispatcher.
   - What's unclear: Whether to extend dispatcher to return empty-chunk ExtractionResult for video, or detect video in IndexerService before calling dispatcher.
   - Recommendation: Extend dispatcher with a VideoStubExtractor that returns `ExtractionResult(file_path=path, mime_type="video/mp4", chunks=[])`. IndexerService then checks `mime_type.startswith("video/")` to trigger keyframe extraction.

4. **Image search UI scope for Phase 14**
   - What we know: QURY-05 and QURY-06 are query requirements; no explicit UI requirement ID for image results in Phase 14. Phase 15 introduces face search UI (UI-06).
   - What's unclear: Whether a new image search page is required in Phase 14 or if text search results can just show image thumbnails inline.
   - Recommendation: Add a minimal image search section to the existing search page — a toggle or separate tab for "Image Search" mode that shows image thumbnails. The `thumbnailUrl` field already exists in `types.ts` (with comment "Phase 14+"). A dedicated `/images` route can be a stretch goal if time allows.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest (existing, configured in backend/pyproject.toml) |
| Config file | backend/pyproject.toml `[tool.pytest.ini_options]` |
| Quick run command | `cd backend && python -m pytest tests/indexer/test_clip_pipeline.py tests/query/test_image_service.py -x -q` |
| Full suite command | `cd backend && python -m pytest tests/ -q` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| EXTR-06 | CLIPPipeline.upsert_image() embeds image file and upserts to `image_clips` | unit | `pytest tests/indexer/test_clip_pipeline.py::test_upsert_image -x` | Wave 0 |
| EXTR-06 | CLIPPipeline.upsert_extracted_image() handles ImageItem bytes via temp file | unit | `pytest tests/indexer/test_clip_pipeline.py::test_upsert_extracted_image -x` | Wave 0 |
| EXTR-06 | IndexerService routes image MIME types to CLIPPipeline | unit | `pytest tests/indexer/test_service.py::test_image_file_triggers_clip -x` | Wave 0 |
| EXTR-07 | extract_keyframes() returns >= 3 frames for a 2-minute test video | unit | `pytest tests/indexer/test_video.py::test_keyframe_count_short_clip -x` | Wave 0 |
| EXTR-07 | extract_keyframes() returns [] for video > 600 seconds | unit | `pytest tests/indexer/test_video.py::test_keyframe_skip_long_video -x` | Wave 0 |
| EXTR-07 | CLIPPipeline.upsert_video_keyframes() embeds and upserts each keyframe | unit | `pytest tests/indexer/test_clip_pipeline.py::test_upsert_video_keyframes -x` | Wave 0 |
| QURY-05 | ImageQueryService.search_by_text() builds correct text vector and queries `image_clips` | unit | `pytest tests/query/test_image_service.py::test_search_by_text -x` | Wave 0 |
| QURY-05 | POST /api/image-search returns ranked results filtered by source access | integration | `pytest tests/query/test_image_router.py::test_image_search_endpoint -x` | Wave 0 |
| QURY-06 | POST /api/image-search/similar accepts UploadFile and returns similar images | integration | `pytest tests/query/test_image_router.py::test_image_similar_endpoint -x` | Wave 0 |

### Sampling Rate
- **Per task commit:** `cd backend && python -m pytest tests/indexer/test_clip_pipeline.py tests/query/test_image_service.py -x -q`
- **Per wave merge:** `cd backend && python -m pytest tests/ -q`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `backend/tests/indexer/test_clip_pipeline.py` — covers EXTR-06 CLIPPipeline unit tests
- [ ] `backend/tests/indexer/test_video.py` — covers EXTR-07 keyframe extraction logic
- [ ] `backend/tests/query/test_image_service.py` — covers QURY-05 ImageQueryService
- [ ] `backend/tests/query/test_image_router.py` — covers QURY-05 + QURY-06 endpoints
- [ ] Framework install: not needed — pytest already installed

## Sources

### Primary (HIGH confidence)
- `qdrant.github.io/fastembed/examples/Supported_Models/` — confirmed Qdrant/clip-ViT-B-32-vision = 512 dim; Qdrant/clip-ViT-B-32-text = 512 dim
- `qdrant.github.io/fastembed/examples/Image_Embedding/` — ImageEmbedding API accepts file paths, not PIL objects
- `aidoczh.com/qdrant/documentation/advanced-tutorials/multimodal-search-fastembed/` — full code example for named vector collection with "image" + "text" vectors at 512 dim each; text query against image vector for cross-modal search
- `fastapi.tiangolo.com/tutorial/request-files/` — UploadFile API; `await file.read()` → bytes
- Project codebase — `EmbedPipeline`, `IndexerService`, `ExtractorDispatcher`, `ImageItem`, `ExtractionResult`, existing `Chunk` pattern, `types.ts` thumbnailUrl stub

### Secondary (MEDIUM confidence)
- `sbert.net/examples/sentence_transformer/applications/image-search/` — confirms CLIP text+image share same embedding space; `SentenceTransformer("clip-ViT-B-32").encode()` accepts PIL
- geeksforgeeks.org OpenCV CAP_PROP_FPS, CAP_PROP_FRAME_COUNT, CAP_PROP_POS_MSEC — time-based frame extraction pattern
- huggingface.co/Qdrant/clip-ViT-B-32-vision — model card confirms ONNX port of sentence-transformers/clip-ViT-B-32

### Tertiary (LOW confidence)
- github.com/qdrant/fastembed issue #357 — note that fastembed clip-ViT-B-32-vision embeddings may differ slightly from HuggingFace openai-clip; acceptable for this use case (internal consistency is what matters for search)

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — fastembed ImageEmbedding / TextEmbedding verified via official docs; OpenCV frame extraction is well-established
- Architecture: HIGH — separate `image_clips` collection pattern confirmed by official Qdrant multimodal tutorial; payload schema follows Phase 12 `text_chunks` convention
- Pitfalls: HIGH for known pitfalls (dimensions, file path input, temp files); MEDIUM for fastembed PIL support (may have been updated since docs)

**Research date:** 2026-03-12
**Valid until:** 2026-04-12 (fastembed releases frequently; verify ImageEmbedding PIL support before planning if >30 days old)
