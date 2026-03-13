---
phase: 14-image-video-pipeline
verified: 2026-03-13T00:00:00Z
status: human_needed
score: 18/18 must-haves verified
re_verification: false
human_verification:
  - test: "Navigate to http://localhost:5173/images (after starting both dev servers)"
    expected: "The page loads, the 'Images' link appears in the nav bar, and the text search box and image upload area are visible"
    why_human: "SvelteKit rendering, nav bar appearance, and UI layout cannot be verified programmatically"
  - test: "In text mode, type a description (e.g. 'sunset over mountains') and click Search"
    expected: "Request is sent to POST /api/image-search; either thumbnail results appear or 'No results found' shows (acceptable if collection empty); no 500 error"
    why_human: "End-to-end CLIP search against a live Qdrant instance; requires actual indexed images or empty-collection graceful path"
  - test: "In 'Find Similar Images' mode, upload a JPEG/PNG file and click Find Similar"
    expected: "POST /api/image-search/similar completes without a 500 error; response is a list (empty or with results); no broken layout"
    why_human: "Multipart upload flow, PIL image parsing, temp file lifecycle — requires live test"
  - test: "Fetch GET /api/image/serve?path=<existing_image_path> (e.g. via curl or DevTools)"
    expected: "Returns 200 with correct Content-Type image/jpeg (or equivalent); image bytes delivered"
    why_human: "FileResponse serving requires a real file on disk and a valid auth session"
---

# Phase 14: Image & Video Pipeline Verification Report

**Phase Goal:** Implement image and video search pipeline using CLIP embeddings — indexing, embedding, query, and frontend
**Verified:** 2026-03-13
**Status:** human_needed
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| #  | Truth | Status | Evidence |
|----|-------|--------|----------|
| 1  | CLIPPipeline.upsert_image() embeds a standalone image file and upserts a point to image_clips | VERIFIED | `backend/app/indexer/clip_pipeline.py` lines 73-92; uuid5 with `file_id:img:frame_index`; upsert called via `_upsert_point()` to `IMAGE_COLLECTION` |
| 2  | CLIPPipeline.upsert_extracted_image() writes ImageItem bytes to a temp file, embeds, upserts, then cleans up | VERIFIED | `clip_pipeline.py` lines 94-113; `_embed_bytes()` uses `NamedTemporaryFile` + `os.unlink` in `finally`; test confirms no temp files remain |
| 3  | CLIPPipeline.upsert_video_keyframes() calls VideoKeyframeExtractor, embeds each frame, upserts per frame | VERIFIED | `clip_pipeline.py` lines 115-148; `self._video_extractor.extract_keyframes()` called; per-frame `_upsert_point()` in loop |
| 4  | VideoKeyframeExtractor.extract_keyframes() returns >= 3 (PIL, float) tuples for a short video | VERIFIED | `video.py` lines 40-58; `n_frames = max(3, ...)` guarantees minimum; `last_ts = (total_frames-1)/fps` spacing fix applied |
| 5  | VideoKeyframeExtractor.extract_keyframes() returns [] for video > 600 seconds | VERIFIED | `video.py` line 36; `if duration_sec <= 0 or duration_sec > VIDEO_MAX_SECONDS: return []` |
| 6  | All point IDs are deterministic uuid5 values | VERIFIED | `clip_pipeline.py`: `uuid.uuid5(uuid.NAMESPACE_URL, f"{file_id}:img:{frame_index}")`, `...ext:...`, `...vid:...`; test asserts exact expected UUIDs |
| 7  | ExtractorDispatcher.extract() returns ExtractionResult with correct image/ MIME for image extensions | VERIFIED | `dispatcher.py` lines 52-53; `IMAGE_EXTENSIONS` frozenset (8 exts) routed to `self._image.extract()` before unsupported fallback |
| 8  | ExtractorDispatcher.extract() returns ExtractionResult with correct video/ MIME for video extensions | VERIFIED | `dispatcher.py` lines 55-56; `VIDEO_EXTENSIONS` frozenset (7 exts) routed to `self._video.extract()` before unsupported fallback |
| 9  | opencv-python is declared in pyproject.toml dependencies | VERIFIED | `pyproject.toml` line 12: `"opencv-python>=4.8.0"` confirmed present |
| 10 | IndexerService._process_file() calls CLIPPipeline.upsert_image() for image/ MIME | VERIFIED | `service.py` lines 94-101; `if result.mime_type.startswith("image/")` guard; `self._clip.upsert_image(...)` called |
| 11 | IndexerService._process_file() calls CLIPPipeline.upsert_video_keyframes() for video/ MIME | VERIFIED | `service.py` lines 102-107; `elif result.mime_type.startswith("video/")` branch; `self._clip.upsert_video_keyframes(...)` called |
| 12 | IndexerService._process_file() calls CLIPPipeline.upsert_extracted_image() for each ImageItem | VERIFIED | `service.py` lines 109-117; loop `for img_item in result.extracted_images` unconditionally inside `if self._clip is not None` |
| 13 | IndexerService accepts optional clip_pipeline; None means CLIP stage is skipped | VERIFIED | `service.py` line 24: `clip_pipeline: CLIPPipeline \| None = None`; `self._clip = clip_pipeline`; `test_clip_skipped_when_none` confirms guard |
| 14 | Stage 4-5 stub comment replaced with real CLIP routing | VERIFIED | Grep for `pass-through stub` in `service.py` returns no matches; Stage 4 block is real code with upsert calls |
| 15 | POST /api/image-search accepts {q} and returns ImageSearchResult list via CLIP cosine similarity | VERIFIED | `image_router.py` lines 83-109; `_get_image_service().search_by_text()`; `run_in_threadpool`; test confirms 200 + ranked list |
| 16 | POST /api/image-search/similar accepts multipart image upload and returns similar images | VERIFIED | `image_router.py` lines 112-160; `file: UploadFile`; PIL validation; temp file write + embed + unlink in finally |
| 17 | ImageQueryService uses TextEmbedding('Qdrant/clip-ViT-B-32-text') — NOT the 768-dim nomic-embed model | VERIFIED | `image_service.py` line 18: `CLIP_TEXT_MODEL = "Qdrant/clip-ViT-B-32-text"`; `self._text_model = TextEmbedding(model_name=CLIP_TEXT_MODEL)` |
| 18 | image_router is mounted in main.py at /api prefix | VERIFIED | `main.py` lines 8, 81: `from app.query.image_router import router as image_router`; `app.include_router(image_router, prefix="/api")` |

**Score:** 18/18 truths verified

---

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `backend/app/indexer/clip_pipeline.py` | CLIPPipeline with upsert_image, upsert_extracted_image, upsert_video_keyframes; exports CLIPPipeline, IMAGE_COLLECTION, CLIP_DIM | VERIFIED | All 3 public methods present; IMAGE_COLLECTION="image_clips", CLIP_DIM=512 exported at module level |
| `backend/app/indexer/video.py` | VideoKeyframeExtractor.extract_keyframes() returning list[(PIL.Image, float)] | VERIFIED | Class present; return type annotation matches; min-3-frame and 600s-skip rules implemented |
| `backend/app/extraction/image.py` | ImageExtractor, VideoStubExtractor, IMAGE_EXTENSIONS, VIDEO_EXTENSIONS | VERIFIED | All 4 exports present; 8 image extensions, 7 video extensions; both return empty chunks + correct MIME |
| `backend/app/extraction/dispatcher.py` | Extended dispatcher routing image and video extensions | VERIFIED | Imports IMAGE_EXTENSIONS, VIDEO_EXTENSIONS; `self._image` and `self._video` instantiated in `__init__`; both branches before fallback |
| `backend/pyproject.toml` | opencv-python>=4.8 in dependencies | VERIFIED | `"opencv-python>=4.8.0"` present |
| `backend/app/indexer/service.py` | IndexerService with Stage 4 CLIP wiring | VERIFIED | Optional clip_pipeline param; 3 upsert call sites; stub comment gone |
| `backend/app/query/image_service.py` | ImageQueryService with search_by_text() and search_by_image(); exports ImageQueryService, ImageSearchResult | VERIFIED | Both methods query `image_clips` collection with `using="clip"`; source filter via MatchAny |
| `backend/app/query/image_router.py` | FastAPI router: POST /image-search, POST /image-search/similar, GET /image/serve | VERIFIED | All 3 endpoints present; auth guards on all; PermissionFilteredQuery on search endpoints |
| `backend/app/main.py` | image_router mounted at /api prefix | VERIFIED | Imported as `router as image_router`; `include_router(image_router, prefix="/api")` on line 81 |
| `frontend/src/routes/images/+page.svelte` | Image search page with text query input, file upload, thumbnail grid | VERIFIED | Text search form, file upload section, results grid using `result.thumbnail_url`; mode toggle; loading/error states |
| `frontend/src/lib/types.ts` | ImageSearchResult interface added | VERIFIED | Lines 41-50; interface has all 7 fields including thumbnail_url |
| `frontend/src/lib/api.ts` | imageSearch() and imageSimilar() helpers added | VERIFIED | Lines 78-99; `imageSearch` POSTs JSON to `/api/image-search`; `imageSimilar` POSTs FormData to `/api/image-search/similar?limit=...` |
| `frontend/src/routes/+layout.svelte` | Nav bar includes link to /images | VERIFIED | Line 16: `<a href="/images" class="...">Images</a>` alongside Search and Directories; uses same Tailwind class pattern |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `backend/app/indexer/clip_pipeline.py` | image_clips Qdrant collection | `QdrantClient.upsert()` with vector name 'clip' | VERIFIED | `_upsert_point()` calls `self._client.upsert(collection_name=IMAGE_COLLECTION, points=[PointStruct(..., vector={"clip": vec}, ...)])` |
| `backend/app/indexer/clip_pipeline.py` | `backend/app/indexer/video.py` | `self._video_extractor.extract_keyframes()` in `upsert_video_keyframes()` | VERIFIED | `VideoKeyframeExtractor` imported at module level; instantiated as `self._video_extractor`; called on line 123 |
| `backend/app/indexer/clip_pipeline.py` | fastembed ImageEmbedding | `self._model.embed()` | VERIFIED | `self._model = ImageEmbedding(model_name="Qdrant/clip-ViT-B-32-vision")`; `_embed_path()` calls `list(self._model.embed([path]))[0].tolist()` |
| `backend/app/extraction/dispatcher.py` | `backend/app/extraction/image.py` | `self._image.extract()` and `self._video.extract()` | VERIFIED | `ImageExtractor` and `VideoStubExtractor` imported and instantiated in `__init__`; routing branches call `.extract(path)` |
| `backend/app/indexer/service.py` | `backend/app/indexer/clip_pipeline.py` | `self._clip.upsert_image/upsert_video_keyframes/upsert_extracted_image()` | VERIFIED | All 3 upsert methods called at lines 96, 103, 112 |
| `backend/app/query/image_router.py` | `backend/app/query/image_service.py` | `_get_image_service()` singleton called per endpoint | VERIFIED | `_get_image_service()` lazy-init pattern; called in `image_search` and `image_similar` endpoint bodies |
| `backend/app/query/image_service.py` | image_clips Qdrant collection | `client.query_points(collection_name='image_clips', using='clip', ...)` | VERIFIED | Both `search_by_text()` and `search_by_image()` call `self._client.query_points(collection_name=IMAGE_COLLECTION, query=..., using="clip", ...)` |
| `backend/app/query/image_router.py` | `backend/app/auth/permissions.py` | `PermissionFilteredQuery Depends()` on both search endpoints | VERIFIED | `pfq: Annotated[PermissionFilteredQuery, Depends()]` on both POST endpoints; `pfq.allowed_source_ids` passed to service methods |
| `frontend/src/routes/images/+page.svelte` | `/api/image-search` | `imageSearch(q)` from api.ts on form submit | VERIFIED | `import { imageSearch, imageSimilar } from '$lib/api.js'`; `results = await imageSearch(query.trim())` in `handleTextSearch()` |
| `frontend/src/routes/images/+page.svelte` | `/api/image/serve` | `<img src={result.thumbnail_url}>` where thumbnail_url = /api/image/serve?path=... | VERIFIED | Line 113: `<img src={result.thumbnail_url} ...>`; `thumbnail_url` is set in `image_router.py` as `/api/image/serve?path={r.file_path}` |

---

### Requirements Coverage

| Requirement | Source Plans | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| EXTR-06 | 14-01, 14-02, 14-03, 14-04 | System generates CLIP semantic embeddings for all images (including images extracted from documents) | SATISFIED | CLIPPipeline handles standalone images, extracted ImageItems, and video keyframes; dispatcher routes image extensions; IndexerService Stage 4 wires it all together |
| EXTR-07 | 14-01, 14-02, 14-03, 14-04 | System extracts keyframes from video clips (min 3 frames; 1 frame/min for clips > 3 min; max 10 min) | SATISFIED | VideoKeyframeExtractor: `max(3, math.floor(duration_sec/60))` frames; VIDEO_MAX_SECONDS=600; VideoStubExtractor routes video MIME; CLIPPipeline.upsert_video_keyframes wires extractor to Qdrant |
| QURY-05 | 14-01, 14-05, 14-06 | User can search images by text description via CLIP semantic search | SATISFIED | ImageQueryService.search_by_text() uses TextEmbedding("Qdrant/clip-ViT-B-32-text") 512-dim; POST /api/image-search endpoint; frontend text mode calls imageSearch() |
| QURY-06 | 14-01, 14-05, 14-06 | User can find images visually similar to a query image (image-to-image CLIP search) | SATISFIED | ImageQueryService.search_by_image() uses ImageEmbedding; POST /api/image-search/similar with UploadFile; frontend upload mode calls imageSimilar() |

No orphaned requirements: REQUIREMENTS.md traceability table assigns exactly EXTR-06, EXTR-07, QURY-05, QURY-06 to Phase 14. All 4 are covered.

---

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| None found | — | — | — | — |

No TODO/FIXME comments, placeholder returns, empty implementations, or stub comments found in any phase 14 implementation file. The earlier "Stage 4-5 stub comment" was verified to be removed (grep returns no matches).

---

### Test Coverage Summary

All Wave 0 skip stubs have been replaced with real passing tests:

| Test File | Tests | Status |
|-----------|-------|--------|
| `backend/tests/indexer/test_clip_pipeline.py` | test_upsert_image, test_upsert_extracted_image, test_upsert_video_keyframes | Real implementations, no skip markers |
| `backend/tests/indexer/test_video.py` | test_keyframe_count_short_clip, test_keyframe_skip_long_video | Real implementations, no skip markers |
| `backend/tests/indexer/test_service.py` | test_image_file_triggers_clip, test_video_file_triggers_clip_keyframes, test_extracted_images_trigger_clip_upsert, test_clip_skipped_when_none | Real implementations, no skip markers |
| `backend/tests/query/test_image_service.py` | test_search_by_text, test_search_by_image | Real implementations, no skip markers |
| `backend/tests/query/test_image_router.py` | test_image_search_endpoint, test_image_similar_endpoint | Real implementations, no skip markers |

---

### Human Verification Required

All automated checks pass. The following items require a live browser and running servers to verify.

#### 1. Image Search Page Renders and Nav Link Appears

**Test:** Start `cd frontend && npm run dev` and `cd backend && uvicorn app.main:app --reload`. Log in and navigate to http://localhost:5173/images.
**Expected:** The page loads without error. The nav bar shows "Search", "Directories", and "Images" links. The Images page displays a mode toggle, a text input, and a "Find Similar Images" button.
**Why human:** SvelteKit rendering, nav bar appearance, responsive layout, and interactive state are not verifiable via static code analysis.

#### 2. Text-to-Image Search Sends Request and Handles Response

**Test:** In text mode, type a description (e.g. "landscape" or "person") and click Search.
**Expected:** A POST to /api/image-search is made. Either thumbnail results appear in a grid (if images are indexed) or "No results found" appears. No 500 error, no broken layout.
**Why human:** Requires a live Qdrant instance. The 404-collection graceful path (returns []) needs confirmation in practice.

#### 3. Image Upload Search Completes Without Error

**Test:** Click "Find Similar Images", upload any valid JPEG/PNG, click "Find Similar".
**Expected:** POST to /api/image-search/similar completes with 200. Either results show or "No results found". No 500, no broken-image icons in results.
**Why human:** Multipart upload flow, PIL image parsing, temp file lifecycle, and fastembed path all interact at runtime.

#### 4. Image Serve Endpoint Delivers Bytes

**Test:** If any images are indexed, use DevTools or curl with auth cookie: `GET /api/image/serve?path=<indexed_image_path>`.
**Expected:** 200 response with correct Content-Type (e.g. image/jpeg) and actual image bytes; not a 404 or 403.
**Why human:** FileResponse requires a real file at the given path and a valid auth session.

---

### Gaps Summary

No blocking gaps found. All 18 observable truths are verified, all 13 artifacts exist and are substantive, all 10 key links are wired, and all 4 requirements are satisfied by concrete code evidence. The `human_needed` status is because Phase 14 Plan 06 is marked `autonomous: false` with a blocking human checkpoint, and the visual/runtime behavior of the /images frontend page cannot be confirmed through static analysis alone.

---

_Verified: 2026-03-13_
_Verifier: Claude (gsd-verifier)_
