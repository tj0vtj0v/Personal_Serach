# Phase 15: Face Pipeline - Research

**Researched:** 2026-03-13
**Domain:** Face detection, ArcFace embeddings, clustering, name assignment, face search
**Confidence:** HIGH (stack), MEDIUM (clustering parameters), HIGH (architecture)

## Summary

Phase 15 adds the full face recognition pipeline on top of the existing image/video infrastructure built in Phase 14. The system needs to: (1) detect faces and generate ArcFace embeddings during indexing (EXTR-08), (2) cluster those embeddings into person groups (FACE-01), (3) let users name clusters and confirm/reject members via a tagging UI (FACE-02, UI-06), (4) search by person name (FACE-03, QURY-07), (5) search by uploading a face photo (QURY-08), and (6) survive re-index runs without losing name assignments (FACE-04).

The standard stack is InsightFace 0.7 with the `buffalo_l` ONNX model for detection + ArcFace recognition, HDBSCAN (via scikit-learn, which ships it as of 1.3+) for initial clustering, and a new SQLite schema for storing face detections, person clusters, and name assignments. The Qdrant `face_embeddings` collection stores the 512-dim ArcFace vectors for fast nearest-neighbor search at query time. This mirrors exactly how Phase 14 built `image_clips` — a Qdrant collection for vectors plus SQLite for relational metadata.

The critical design decision for re-index stability (FACE-04) is the two-table schema: a `face_detections` table (per-face, tied to file+bbox) and a `persons` table (stable cluster identities with optional name). During incremental indexing, new faces are matched to existing persons via Qdrant nearest-neighbor search rather than re-running global clustering, so existing name assignments are preserved. Full re-clustering (HDBSCAN on all embeddings) is a separate admin operation.

**Primary recommendation:** Use InsightFace `buffalo_l` + HDBSCAN (scikit-learn) + Qdrant `face_embeddings` collection (cosine, 512-dim) + two SQLite tables (`face_detections`, `persons`). Mirror the CLIPPipeline + ImageQueryService pattern established in Phase 14.

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| EXTR-08 | System runs face detection and generates ArcFace embeddings for all faces found in images and video frames | InsightFace buffalo_l provides SCRFD detection + ArcFace recognition; `normed_embedding` is the 512-dim output; wired into IndexerService after CLIP stage |
| FACE-01 | System clusters detected face embeddings into groups representing distinct people | HDBSCAN with cosine metric on 512-dim ArcFace vectors; run post-index via a ClusteringService; stored in `persons` table |
| FACE-02 | User can review face clusters in a tagging UI, confirm or reject cluster members, and assign a name to a cluster | REST endpoints: list clusters with face thumbnails, PATCH to assign name, POST to confirm/reject individual detections; SvelteKit `/faces` page |
| FACE-03 | User can search for a person by their assigned name and retrieve all images containing that person | SQL lookup `persons.name` -> `face_detections.file_id` -> file paths; no vector search needed for name lookup |
| FACE-04 | System persists face name tags across re-index runs | Two-table schema: new faces matched to existing `persons` via Qdrant ANN; `persons.name` never touched during incremental index |
| QURY-07 | User can search for a person by name and see all images/frames containing that person | `GET /api/faces/search?name=Alice` -> join persons + face_detections -> image paths + thumbnails |
| QURY-08 | User can upload a face photo to find all matching images/frames of that person | `POST /api/faces/search/upload` -> InsightFace extract embedding -> Qdrant ANN -> return matched images |
| UI-06 | User can review face clusters, assign names, and confirm/reject cluster members from the face tagging page | `/faces` SvelteKit route: cluster grid, per-cluster member carousel, name input, confirm/reject buttons |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| insightface | 0.7.3 | Face detection (SCRFD) + ArcFace recognition; yields `normed_embedding` (512-dim) | Industry standard; buffalo_l is the best-accuracy pre-built ONNX bundle; used by Immich, ComfyUI, etc. |
| onnxruntime-gpu | >=1.17.0 | ONNX backend with CUDAExecutionProvider for RTX 4070 Ti | Required by insightface for GPU; CUDA 12 support landed in 1.17 |
| scikit-learn | already in env via sentence-transformers | HDBSCAN clustering (`sklearn.cluster.HDBSCAN`) | HDBSCAN is in scikit-learn >= 1.3; no extra package needed |
| numpy | already in env | Embedding array manipulation, cosine distance matrix | Required by insightface anyway |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| opencv-python | already in env (Phase 14) | Decode image bytes to BGR array for InsightFace | InsightFace `get()` requires BGR numpy array, not PIL |
| pillow | already in env | Load image/video frame for pre-processing, thumbnail crop | Crop face bounding boxes for UI thumbnails |
| onnxruntime | (CPU fallback) | CPU-only inference on Jetson Xavier or CPU_ONLY tier | Install instead of onnxruntime-gpu on ARM64 / no-GPU hosts |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| InsightFace buffalo_l | deepface / dlib / face_recognition | InsightFace has the best ONNX packaging and highest accuracy; deepface wraps multiple backends with overhead; dlib C++ build is fragile on Windows |
| HDBSCAN (sklearn) | standalone hdbscan package | sklearn HDBSCAN added in 1.3, already in env, no extra dep; standalone hdbscan has slightly better docs but adds a package |
| HDBSCAN | DBSCAN | HDBSCAN finds clusters of varying density, no epsilon to tune, handles noise natively — Immich uses a DBSCAN-derived approach but HDBSCAN is the modern upgrade |
| Qdrant face_embeddings collection | SQLite vector via sqlite-vec | Qdrant is already running; consistent with image_clips pattern; ANN search at scale |

**Installation:**
```bash
# RTX 4070 Ti (Windows) — GPU path
uv add insightface onnxruntime-gpu

# Jetson Xavier / CPU_ONLY — CPU path (STATE.md note confirmed)
uv add insightface onnxruntime
```

Note: insightface requires `numpy` and `opencv-python`, both already in the project.

## Architecture Patterns

### Recommended Project Structure
```
backend/app/
├── indexer/
│   ├── face_pipeline.py      # FacePipeline: detect + embed + upsert to Qdrant (EXTR-08)
│   └── cluster_service.py    # ClusteringService: HDBSCAN on all face_embeddings (FACE-01)
├── query/
│   ├── face_router.py        # FastAPI router: /faces/* endpoints (FACE-02/03, QURY-07/08)
│   └── face_service.py       # FaceQueryService: name search + upload search (QURY-07/08)
backend/alembic/versions/
│   └── 0004_face_pipeline.py # Migration: face_detections + persons tables
frontend/src/routes/
│   └── faces/
│       └── +page.svelte      # Face tagging page (UI-06)
frontend/src/lib/
│   ├── types.ts              # FaceCluster, FaceDetection, PersonSearchResult types
│   └── api.ts                # faceClusters(), assignName(), confirmFace(), faceSearch(), faceUploadSearch()
```

### Pattern 1: FacePipeline (mirrors CLIPPipeline)
**What:** A class that accepts an image file path or PIL image, runs InsightFace detection, gets ArcFace embeddings, and upserts to a Qdrant `face_embeddings` collection. Also records each detection in the `face_detections` SQLite table and assigns a `person_id` via nearest-neighbor lookup.
**When to use:** Called from `IndexerService._process_file()` after the CLIP stage (Stage 4), for image files and video keyframes.

```python
# Source: InsightFace python-package README + Phase 14 CLIPPipeline pattern
import insightface
import cv2
import numpy as np
from qdrant_client.models import Distance, VectorParams, PointStruct

FACE_COLLECTION = "face_embeddings"
FACE_DIM = 512  # ArcFace normed_embedding dimension

class FacePipeline:
    def __init__(self, qdrant_client, session, providers=None):
        self._client = qdrant_client
        self._session = session
        # providers=['CUDAExecutionProvider', 'CPUExecutionProvider'] for GPU
        # providers=['CPUExecutionProvider'] for Jetson/CPU_ONLY
        self._app = insightface.app.FaceAnalysis(
            name='buffalo_l',
            providers=providers or ['CUDAExecutionProvider', 'CPUExecutionProvider']
        )
        self._app.prepare(ctx_id=0, det_size=(640, 640))
        self._ensure_collection()

    def _ensure_collection(self):
        if not self._client.collection_exists(FACE_COLLECTION):
            self._client.create_collection(
                collection_name=FACE_COLLECTION,
                vectors_config=VectorParams(size=FACE_DIM, distance=Distance.COSINE),
            )

    def process_image(self, file_id: int, source_id: int, file_path: str) -> list[str]:
        """Detect all faces, upsert embeddings, return list of Qdrant point IDs."""
        img = cv2.imread(file_path)  # InsightFace requires BGR numpy array
        if img is None:
            return []
        faces = self._app.get(img)
        point_ids = []
        for i, face in enumerate(faces):
            if face.det_score < 0.5:  # filter low-confidence detections
                continue
            emb = face.normed_embedding.tolist()  # 512-dim normalized ArcFace vector
            bbox = face.bbox.tolist()             # [x1, y1, x2, y2]
            point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{file_id}:face:{i}"))
            self._client.upsert(
                collection_name=FACE_COLLECTION,
                points=[PointStruct(id=point_id, vector=emb, payload={
                    "file_id": file_id, "source_id": source_id,
                    "file_path": file_path, "face_index": i, "bbox": bbox,
                })]
            )
            # Assign or create person_id via nearest-neighbor
            person_id = self._assign_person(emb, point_id)
            # Record in SQLite
            self._record_detection(file_id, point_id, person_id, bbox, face.det_score)
            point_ids.append(point_id)
        return point_ids
```

### Pattern 2: Incremental Person Assignment (FACE-04 stability)
**What:** When a new face is indexed, query the `face_embeddings` Qdrant collection for the nearest neighbor. If the best match score exceeds a threshold (empirically ~0.45 cosine similarity) and the matched point has an associated `person_id`, assign that `person_id` to the new face. Otherwise create a new unassigned face detection (cluster_id = NULL until next HDBSCAN run).
**When to use:** During every `FacePipeline.process_image()` call in incremental indexing.

```python
# Source: Immich facial recognition approach + Qdrant nearest-neighbor pattern
def _assign_person(self, embedding: list[float], exclude_point_id: str) -> int | None:
    hits = self._client.query_points(
        collection_name=FACE_COLLECTION,
        query=embedding,
        limit=2,  # top 2 — first may be the point just upserted
        with_payload=True,
    )
    for hit in hits.points:
        if str(hit.id) == exclude_point_id:
            continue
        if hit.score >= 0.45:  # cosine similarity threshold — tunable
            # Look up person_id from face_detections table
            det = self._session.query(FaceDetection).filter_by(
                vector_id=str(hit.id)
            ).first()
            if det and det.person_id:
                return det.person_id
        break
    return None
```

### Pattern 3: HDBSCAN Clustering (FACE-01)
**What:** A `ClusteringService` that loads all face embeddings from Qdrant, runs HDBSCAN with cosine metric, creates or updates `persons` rows for each cluster, and writes cluster assignments back to `face_detections`. Called as a one-shot post-index operation (e.g., via `POST /api/faces/cluster`).
**When to use:** After first bulk index, or when user triggers re-cluster from UI.

```python
# Source: scikit-learn HDBSCAN docs + face clustering best practices
from sklearn.cluster import HDBSCAN
import numpy as np

class ClusteringService:
    def run(self, session, qdrant_client) -> dict:
        # 1. Fetch all embeddings from Qdrant (scroll all points)
        points, _ = qdrant_client.scroll(
            collection_name="face_embeddings",
            with_vectors=True, with_payload=True, limit=10_000
        )
        if len(points) < 2:
            return {"clusters": 0, "noise": 0}

        embeddings = np.array([p.vector for p in points])
        vector_ids = [str(p.id) for p in points]

        # HDBSCAN: cosine metric; min_cluster_size=3 means at least 3 faces
        # to form a person cluster; noise points get label -1
        clusterer = HDBSCAN(
            min_cluster_size=3,
            metric='cosine',
            cluster_selection_epsilon=0.3,  # merge nearby clusters
        )
        labels = clusterer.fit_predict(embeddings)

        # 2. Map cluster labels to person rows (create if new, preserve named ones)
        # ...update face_detections.person_id based on labels...
        # ...return stats...
```

**HDBSCAN cosine metric note:** scikit-learn's HDBSCAN implementation uses the `BallTree` or `brute` algorithm depending on the metric. Cosine is not in the BallTree-compatible list, so it silently uses `brute` force — this is correct behavior and fine for up to ~100k points. There is a reported issue (sklearn#28631) where `metric='cosine'` raises `InvalidParameterError` in some versions; workaround is `metric='precomputed'` with a pre-computed cosine distance matrix: `1 - (embeddings @ embeddings.T)`.

### Pattern 4: Face Search by Name (QURY-07)
**What:** Pure SQL — look up `persons` by name, join to `face_detections`, return all matching file paths with thumbnails.
**When to use:** `GET /api/faces/search?name=Alice`

```python
# Source: SQLAlchemy ORM pattern used across this codebase
def search_by_name(self, name: str, session: Session) -> list[FaceSearchResult]:
    persons = session.query(Person).filter(
        Person.name.ilike(f"%{name}%")
    ).all()
    results = []
    for person in persons:
        for det in person.detections:
            results.append(FaceSearchResult(
                file_path=det.file.path,
                person_name=person.name,
                bbox=det.bbox,
                score=det.det_score,
                thumbnail_url=f"/api/image/serve?path={det.file.path}",
            ))
    return results
```

### Pattern 5: Face Search by Upload (QURY-08)
**What:** Accept a multipart image upload, run InsightFace on it to extract the face embedding, query Qdrant `face_embeddings` for nearest neighbors above threshold, map results back to file paths. Mirrors `image_similar` endpoint pattern.
**When to use:** `POST /api/faces/search/upload`

### Anti-Patterns to Avoid
- **Storing raw image bytes in SQLite:** Store only bounding box + vector_id. Face thumbnail serving reuses `GET /api/image/serve?path=...` with a bbox crop param.
- **Re-running HDBSCAN on every index run:** This destroys incremental stability. Use ANN assignment for new faces; reserve HDBSCAN for bulk clustering.
- **Loading InsightFace model per request:** Use a module-level singleton (same pattern as `_RERANKER` in query/service.py and `_image_query_service` in image_router.py).
- **Using ViT-L/14 CLIP instead of ArcFace for faces:** ArcFace is purpose-built for face identity. CLIP faces are for semantic similarity, not identity verification.
- **Using `metric='cosine'` directly in HDBSCAN if sklearn raises InvalidParameterError:** Use precomputed cosine distance matrix instead (`metric='precomputed'`).

## DB Schema (New Tables via Migration 0004)

```sql
-- persons: stable identity clusters; name survives re-index
CREATE TABLE persons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,                        -- NULL until user assigns a name (FACE-02)
    cover_vector_id TEXT,             -- Qdrant point_id of the "representative" face
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);

-- face_detections: one row per detected face in each image/frame
CREATE TABLE face_detections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id INTEGER NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    person_id INTEGER REFERENCES persons(id) ON DELETE SET NULL,
    vector_id TEXT NOT NULL UNIQUE,   -- Qdrant point_id in face_embeddings collection
    bbox TEXT NOT NULL,               -- JSON [x1, y1, x2, y2] pixel coordinates
    det_score REAL NOT NULL,          -- InsightFace detection confidence 0-1
    confirmed INTEGER NOT NULL DEFAULT 0,  -- 1 = user confirmed this face belongs to person
    created_at DATETIME NOT NULL
);
CREATE INDEX ix_face_detections_file_id ON face_detections(file_id);
CREATE INDEX ix_face_detections_person_id ON face_detections(person_id);
```

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Face detection | Custom MTCNN or Haar cascade | InsightFace buffalo_l SCRFD | SCRFD is state-of-the-art; handles occlusion, small faces, lighting |
| ArcFace embeddings | Custom ResNet + ArcFace loss | InsightFace buffalo_l recognition model | Pre-trained on WebFace600K; 512-dim normalized vectors ready to go |
| Face image loading | Custom image decode to InsightFace format | `cv2.imread(path)` | InsightFace requires BGR numpy array; opencv is already in the project (Phase 14) |
| Clustering algorithm | K-means or custom agglomerative | HDBSCAN (sklearn.cluster.HDBSCAN) | K-means needs k upfront; HDBSCAN handles unknown count of people and noisy data |
| Vector storage | SQLite BLOB for embeddings | Qdrant face_embeddings collection | ANN search at scale; consistent with image_clips; payload filtering already proven |
| Thumbnail serving | New endpoint | Reuse `GET /api/image/serve?path=...` | Already authenticated and working; add optional `bbox` query param for cropped thumbnails |

**Key insight:** InsightFace's `buffalo_l` model is self-contained — detection, alignment, and recognition are all bundled. One `app.get(img)` call returns all face objects with `normed_embedding` ready to use.

## Common Pitfalls

### Pitfall 1: InsightFace Requires BGR, Not RGB
**What goes wrong:** OpenCV loads images as BGR; PIL as RGB. Passing RGB to InsightFace `app.get()` gives wrong detections.
**Why it happens:** OpenCV convention is BGR; InsightFace (OpenCV-based) expects BGR.
**How to avoid:** Always use `cv2.imread(path)` for InsightFace input, not `PIL.Image.open()`.
**Warning signs:** Face bounding boxes shifted or missing; detection confidence unexpectedly low.

### Pitfall 2: onnxruntime-gpu vs onnxruntime Conflict
**What goes wrong:** Having both `onnxruntime` and `onnxruntime-gpu` installed causes InsightFace to silently fall back to CPU.
**Why it happens:** Package conflict; first imported wins.
**How to avoid:** Install exactly one: `onnxruntime-gpu` for RTX 4070 Ti, `onnxruntime` for Jetson/CPU_ONLY. The pyproject.toml currently has neither — add `onnxruntime-gpu` as a conditional dep or document the two install paths.
**Warning signs:** Indexing face embeddings takes >5s per image instead of <100ms.

### Pitfall 3: HDBSCAN cosine Metric Version Incompatibility
**What goes wrong:** `sklearn.cluster.HDBSCAN(metric='cosine')` raises `InvalidParameterError` on some scikit-learn versions.
**Why it happens:** scikit-learn HDBSCAN validates metric against BallTree's list; cosine is not in it.
**How to avoid:** Use precomputed distance matrix: `dist = 1.0 - (embeddings @ embeddings.T); clusterer = HDBSCAN(metric='precomputed', ...)`.
**Warning signs:** `ValueError: metric 'cosine' is not valid for HDBSCAN`.

### Pitfall 4: HDBSCAN Re-run Destroys Named Clusters
**What goes wrong:** Running HDBSCAN on every index generates new cluster label integers with no relationship to previous run. Named persons get remapped to different clusters.
**Why it happens:** HDBSCAN labels are ordinal — label 0 from run 1 ≠ label 0 from run 2.
**How to avoid:** Use ANN-based incremental assignment for new faces. Reserve HDBSCAN for bulk initial clustering and explicit admin re-cluster. Match new HDBSCAN clusters to existing persons by embedding centroid similarity.

### Pitfall 5: Detection Threshold Too Low, Too Many Noise Faces
**What goes wrong:** Every smudged or partially-visible face gets indexed; clusters become noisy; UI overwhelmed.
**Why it happens:** Default `det_score` from InsightFace can include very low-confidence detections.
**How to avoid:** Filter with `face.det_score >= 0.5`. Tunable via env var `FACE_DET_THRESHOLD`.

### Pitfall 6: buffalo_l Auto-download Fails in Air-gapped Environments
**What goes wrong:** First `FaceAnalysis(name='buffalo_l')` call tries to download ~326 MB from InsightFace CDN. Fails on offline or restricted networks.
**Why it happens:** insightface downloads model packages on demand.
**How to avoid:** Pre-download model to `~/.insightface/models/buffalo_l/` before first run. Document this in deployment notes. The Qdrant model auto-download (fastembed) had the same pattern — same solution.

### Pitfall 7: Large Images Cause VRAM OOM During Face Pipeline
**What goes wrong:** InsightFace SCRFD runs at `det_size=(640, 640)` by default; high-megapixel images are resized internally. But running face detection immediately after CLIP (which also uses VRAM) can tip a 12GB card.
**Why it happens:** CLIP model is already resident in VRAM; adding SCRFD + ArcFace weights.
**How to avoid:** Face pipeline runs at `det_size=(640, 640)` (same as buffalo_l default). InsightFace models are small (~326 MB total for buffalo_l). Combined with CLIP (~340 MB) this is well within 12 GB. On Jetson Xavier, use CPU onnxruntime — VRAM is not shared anyway.

## Code Examples

### InsightFace Basic Usage
```python
# Source: InsightFace python-package README (github.com/deepinsight/insightface)
import insightface
import cv2

# Initialize once at module level
app = insightface.app.FaceAnalysis(
    name='buffalo_l',
    providers=['CUDAExecutionProvider', 'CPUExecutionProvider']
)
app.prepare(ctx_id=0, det_size=(640, 640))

# Per-image processing
img = cv2.imread('/path/to/photo.jpg')   # BGR numpy array required
faces = app.get(img)                      # list of Face objects

for face in faces:
    print(face.det_score)          # float, detection confidence 0-1
    print(face.bbox)               # np.array([x1, y1, x2, y2])
    print(face.normed_embedding)   # np.array(512,), L2-normalized ArcFace vector
```

### Qdrant face_embeddings Collection Setup
```python
# Source: Qdrant client docs + Phase 14 CLIPPipeline pattern (clip_pipeline.py)
from qdrant_client.models import Distance, VectorParams

# ArcFace produces 512-dim L2-normalized vectors — use Cosine distance
client.create_collection(
    collection_name="face_embeddings",
    vectors_config=VectorParams(size=512, distance=Distance.COSINE),
)
```

Note: Unlike `image_clips` which uses a named vector (`{"clip": VectorParams(...)}`), `face_embeddings` uses an unnamed (default) vector. This is simpler since there's only one vector per point.

### HDBSCAN Clustering with Precomputed Distance
```python
# Source: scikit-learn HDBSCAN docs + issue #28631 workaround
import numpy as np
from sklearn.cluster import HDBSCAN

embeddings = np.array([...])  # shape (N, 512), L2-normalized

# Precomputed cosine distance avoids metric validation issue
cosine_dist = 1.0 - (embeddings @ embeddings.T)
cosine_dist = np.clip(cosine_dist, 0.0, 2.0)  # clamp floating point errors

clusterer = HDBSCAN(
    min_cluster_size=3,          # minimum photos to form a person cluster
    metric='precomputed',
    cluster_selection_epsilon=0.0,
)
labels = clusterer.fit_predict(cosine_dist)
# labels[i] == -1  → noise (unassigned)
# labels[i] >= 0   → cluster index (person group)
```

### InsightFace CPU Provider for Jetson / CPU_ONLY
```python
# Source: InsightFace README — provider selection
# STATE.md note: "onnxruntime-gpu has no ARM64 PyPI wheel — use CPU onnxruntime + buffalo_sc for InsightFace"
import insightface

# On Jetson Xavier: use buffalo_sc (smaller model) + CPUExecutionProvider
app = insightface.app.FaceAnalysis(
    name='buffalo_sc',   # 16MB vs 326MB; detection + recognition only
    providers=['CPUExecutionProvider']
)
app.prepare(ctx_id=-1, det_size=(320, 320))  # ctx_id=-1 = CPU
```

### Face Upload Search Pattern (mirrors image_similar endpoint)
```python
# Source: image_router.py pattern (Phase 14)
@router.post("/faces/search/upload", dependencies=[Depends(get_current_user)])
async def face_search_upload(
    file: UploadFile = File(...),
    pfq: Annotated[PermissionFilteredQuery, Depends()] = None,
    limit: int = 20,
) -> list[FaceSearchResponse]:
    data = await file.read()
    img_array = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    faces = _get_face_pipeline()._app.get(img_array)
    if not faces:
        return []
    # Use highest-confidence face's embedding
    best_face = max(faces, key=lambda f: f.det_score)
    emb = best_face.normed_embedding.tolist()
    svc = _get_face_service()
    return await run_in_threadpool(svc.search_by_embedding, emb, pfq.allowed_source_ids, limit)
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| dlib HOG + FaceNet (128-dim) | InsightFace SCRFD + ArcFace (512-dim) | ~2021 | 2x embedding capacity; better accuracy on small/occluded faces |
| Manual epsilon tuning for DBSCAN | HDBSCAN (no epsilon) | ~2020 | Fewer parameters; handles variable-density clusters |
| Per-face kNN with fixed threshold | Two-phase: HDBSCAN bulk + ANN incremental | ~2022 (Immich pattern) | Stable cluster identities across re-index runs |
| MXNet-backed InsightFace | ONNX-backed InsightFace >=0.2 | 2021 | Portable across hardware; no MXNet dep |

**Deprecated/outdated:**
- `insightface < 0.2`: MXNet backend — avoid; ONNX is the current standard
- `buffalo_m`: No longer recommended; buffalo_l (accuracy) or buffalo_sc (speed) are the two standard choices
- Using `face_recognition` Python package (dlib-based): Fragile C++ build on Windows; inferior accuracy to InsightFace

## Open Questions

1. **Jetson Xavier: onnxruntime-gpu ARM64 availability**
   - What we know: STATE.md explicitly notes "onnxruntime-gpu has no ARM64 PyPI wheel — use CPU onnxruntime + buffalo_sc for InsightFace" — this is a confirmed decision
   - What's unclear: Whether this constraint is still accurate for onnxruntime >= 1.17 in 2026
   - Recommendation: Honor the STATE.md decision; add a HARDWARE_PROFILE-based provider selector in FacePipeline constructor; document that Jetson users need `uv add onnxruntime` not `onnxruntime-gpu`

2. **HDBSCAN cosine metric compatibility at runtime**
   - What we know: There is a known sklearn issue (#28631) with `metric='cosine'` in HDBSCAN on some versions; workaround is `metric='precomputed'`
   - What's unclear: Whether the installed scikit-learn version (pulled in by sentence-transformers) hits this bug
   - Recommendation: Use `metric='precomputed'` with cosine distance matrix by default; test in Wave 0 to confirm

3. **ANN threshold for incremental person assignment**
   - What we know: 0.45 cosine similarity is a common starting point for ArcFace; Immich uses DBSCAN with eps~0.5
   - What's unclear: Optimal threshold depends on real photo collection diversity
   - Recommendation: Make threshold configurable via env var `FACE_MATCH_THRESHOLD` (default 0.45); document that lower = fewer false merges but more fragmentation

4. **Clustering trigger timing**
   - What we know: Running HDBSCAN on every index run is an anti-pattern (destroys stability)
   - What's unclear: Whether to trigger clustering automatically after bulk index or only on user request
   - Recommendation: Trigger automatically only after full (non-incremental) source index via `POST /api/index/run`; expose `POST /api/faces/cluster` for manual re-trigger; flag in UI when unclustered faces exist

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 9.x |
| Config file | `backend/pyproject.toml` (`[tool.pytest.ini_options]`) |
| Quick run command | `cd backend && python -m pytest tests/indexer/test_face_pipeline.py tests/query/test_face_service.py -x -q` |
| Full suite command | `cd backend && python -m pytest tests/ -x -q` |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| EXTR-08 | FacePipeline.process_image() detects faces and upserts 512-dim vectors | unit | `pytest tests/indexer/test_face_pipeline.py::test_process_image_upserts_points -x` | Wave 0 |
| EXTR-08 | FacePipeline.process_image() filters det_score < 0.5 | unit | `pytest tests/indexer/test_face_pipeline.py::test_low_confidence_filtered -x` | Wave 0 |
| EXTR-08 | FacePipeline skips non-image files gracefully | unit | `pytest tests/indexer/test_face_pipeline.py::test_non_image_returns_empty -x` | Wave 0 |
| FACE-01 | ClusteringService.run() assigns cluster labels via HDBSCAN | unit | `pytest tests/indexer/test_cluster_service.py::test_clustering_assigns_persons -x` | Wave 0 |
| FACE-01 | Noise points (label=-1) do not create persons | unit | `pytest tests/indexer/test_cluster_service.py::test_noise_no_person -x` | Wave 0 |
| FACE-02 | PATCH /api/faces/{person_id}/name assigns name to person | integration | `pytest tests/query/test_face_router.py::test_assign_name -x` | Wave 0 |
| FACE-02 | POST /api/faces/detections/{id}/confirm sets confirmed=1 | integration | `pytest tests/query/test_face_router.py::test_confirm_detection -x` | Wave 0 |
| FACE-03/QURY-07 | GET /api/faces/search?name=Alice returns matching images | integration | `pytest tests/query/test_face_service.py::test_search_by_name -x` | Wave 0 |
| FACE-04 | Existing person_id preserved when re-indexing same image | unit | `pytest tests/indexer/test_face_pipeline.py::test_reindex_preserves_person -x` | Wave 0 |
| QURY-08 | POST /api/faces/search/upload extracts embedding and queries Qdrant | integration | `pytest tests/query/test_face_router.py::test_upload_search -x` | Wave 0 |
| UI-06 | Frontend face tagging page renders clusters | unit (Vitest) | `cd frontend && npx vitest run src/routes/faces` | Wave 0 |

### Sampling Rate
- **Per task commit:** `cd backend && python -m pytest tests/indexer/test_face_pipeline.py tests/query/test_face_service.py -x -q`
- **Per wave merge:** `cd backend && python -m pytest tests/ -x -q`
- **Phase gate:** Full backend + frontend suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `backend/tests/indexer/test_face_pipeline.py` — covers EXTR-08, FACE-04
- [ ] `backend/tests/indexer/test_cluster_service.py` — covers FACE-01
- [ ] `backend/tests/query/test_face_service.py` — covers FACE-03, QURY-07, QURY-08
- [ ] `backend/tests/query/test_face_router.py` — covers FACE-02, QURY-07, QURY-08 router layer
- [ ] `backend/tests/indexer/conftest.py` — needs FacePipeline fixture with mocked `insightface.app.FaceAnalysis`
- [ ] Alembic migration `0004_face_pipeline.py` — new tables before any tests run
- [ ] `frontend/src/routes/faces/+page.svelte` — UI-06

## Sources

### Primary (HIGH confidence)
- InsightFace GitHub (deepinsight/insightface) — FaceAnalysis API, buffalo_l model, provider selection
- InsightFace python-package README — `app.get()`, `normed_embedding`, `det_score`, `bbox` attributes
- Phase 14 CLIPPipeline codebase (`backend/app/indexer/clip_pipeline.py`) — structural pattern to mirror
- Phase 14 ImageQueryService + image_router — router pattern to mirror for face endpoints
- scikit-learn HDBSCAN docs (scikit-learn.org) — HDBSCAN class parameters and cosine metric behavior
- PROJECT STATE.md — Jetson Xavier `onnxruntime-gpu` ARM64 constraint (confirmed architectural decision)

### Secondary (MEDIUM confidence)
- Immich facial recognition docs (docs.immich.app) — incremental clustering approach: preserve clusters from previous round + ANN assignment for new faces
- PyPI insightface 0.7 — confirmed `onnxruntime-gpu` manual install requirement for GPU
- sklearn GitHub issue #28631 — `metric='cosine'` HDBSCAN validation bug; `metric='precomputed'` workaround verified

### Tertiary (LOW confidence)
- Various Medium posts on face clustering with DBSCAN/HDBSCAN — confirmed HDBSCAN is the current standard for face clustering without a known k; parameter recommendations (min_cluster_size=3) are empirical starting points, not formally validated

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — InsightFace buffalo_l + HDBSCAN + Qdrant pattern is the established approach; all libraries confirmed available
- Architecture: HIGH — mirrors proven Phase 14 patterns exactly; two-table schema is the standard approach for face identity systems
- Pitfalls: HIGH — BGR vs RGB, onnxruntime conflict, HDBSCAN cosine bug all confirmed from official sources and issue trackers
- Clustering parameters: MEDIUM — threshold 0.45 and min_cluster_size=3 are empirically reasonable starting points; real-world tuning required

**Research date:** 2026-03-13
**Valid until:** 2026-06-13 (stable ecosystem; InsightFace 0.7 has been stable since 2022)
