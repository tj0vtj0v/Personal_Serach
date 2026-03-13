---
phase: 14-image-video-pipeline
plan: 02
subsystem: indexer
tags: [clip, fastembed, qdrant, opencv, pillow, image-embedding, video-keyframes]

# Dependency graph
requires:
  - phase: 14-01
    provides: Wave 0 stubs for CLIPPipeline and VideoKeyframeExtractor in test files
  - phase: 12-text-indexing-pipeline
    provides: EmbedPipeline uuid5 point ID pattern and QdrantClient upsert convention
provides:
  - CLIPPipeline class with upsert_image, upsert_extracted_image, upsert_video_keyframes methods
  - VideoKeyframeExtractor.extract_keyframes() returning list[(PIL.Image, float)]
  - image_clips Qdrant collection creation with 512-dim CLIP vectors
  - 5 passing unit tests replacing Wave 0 skips
affects:
  - 14-03 (ImageExtractor uses CLIPPipeline for standalone image indexing)
  - 14-04 (video indexing uses VideoKeyframeExtractor via CLIPPipeline)
  - 14-05 (query pipeline searches image_clips collection)

# Tech tracking
tech-stack:
  added:
    - fastembed ImageEmbedding (Qdrant/clip-ViT-B-32-vision, 512-dim)
    - opencv-python cv2.VideoCapture for keyframe extraction
  patterns:
    - TDD Red-Green per task with atomic commits
    - uuid5(NAMESPACE_URL, f"{file_id}:{scheme}:{index}") for deterministic Qdrant point IDs
    - ImageEmbedding mocked at class level in tests — no ONNX model download during CI
    - Temp file pattern for in-memory bytes embedding (write → embed → unlink in finally)

key-files:
  created:
    - backend/app/indexer/clip_pipeline.py
    - backend/app/indexer/video.py
  modified:
    - backend/tests/indexer/test_clip_pipeline.py
    - backend/tests/indexer/test_video.py

key-decisions:
  - "VideoKeyframeExtractor: use (total_frames-1)/fps as last_ts instead of duration_sec — avoids seeking past end of video where cv2.read() returns False"
  - "CLIPPipeline: mock ImageEmbedding at module level (patch app.indexer.clip_pipeline.ImageEmbedding) — prevents 340 MB ONNX model download during tests"
  - "Video skip threshold: VIDEO_MAX_SECONDS=600 (10 minutes) per REQUIREMENTS.md out-of-scope definition"
  - "Minimum 3 keyframes guaranteed for any valid video within the duration limit — 1 per minute after the first 3"

patterns-established:
  - "CLIP temp file embed: write bytes to NamedTemporaryFile, embed via path, unlink in finally block"
  - "Video frame timestamp: use frame-index spacing (i * last_ts / (n_frames-1)) not duration-based spacing"

requirements-completed: [EXTR-06, EXTR-07]

# Metrics
duration: 25min
completed: 2026-03-13
---

# Phase 14 Plan 02: CLIPPipeline and VideoKeyframeExtractor Summary

**CLIP image embedding pipeline (512-dim ViT-B/32) and OpenCV keyframe extractor with deterministic uuid5 point IDs, temp-file cleanup guarantees, and 5 passing unit tests replacing Wave 0 skips**

## Performance

- **Duration:** ~25 min
- **Started:** 2026-03-13T00:00:00Z
- **Completed:** 2026-03-13T00:25:00Z
- **Tasks:** 2 (each with RED + GREEN sub-phases)
- **Files modified:** 4

## Accomplishments
- `VideoKeyframeExtractor.extract_keyframes()` using OpenCV with >= 3 frame guarantee, 10-minute skip rule
- `CLIPPipeline` with three upsert methods handling standalone images, extracted bytes, and video keyframes
- All 5 Wave 0 test stubs replaced with real passing tests — no ONNX model download required in CI
- Deterministic uuid5 point IDs matching EmbedPipeline convention for idempotent upserts

## Task Commits

Each task was committed atomically:

1. **Task 1 RED: VideoKeyframeExtractor failing tests** - `417cff1` (test)
2. **Task 1 GREEN: VideoKeyframeExtractor implementation** - `4dedd9d` (feat)
3. **Task 2 RED: CLIPPipeline failing tests** - `b7f7b98` (test)
4. **Task 2 GREEN: CLIPPipeline implementation** - `1117bbf` (feat)

_Note: TDD tasks have separate RED (test) and GREEN (implementation) commits_

## Files Created/Modified
- `backend/app/indexer/video.py` - VideoKeyframeExtractor using cv2.VideoCapture, returns (PIL.Image, float) tuples
- `backend/app/indexer/clip_pipeline.py` - CLIPPipeline with upsert_image/upsert_extracted_image/upsert_video_keyframes
- `backend/tests/indexer/test_video.py` - 2 passing tests: synthetic video frame count, long-video skip via mock
- `backend/tests/indexer/test_clip_pipeline.py` - 3 passing tests: upsert_image, upsert_extracted_image, upsert_video_keyframes

## Decisions Made

- **Timestamp spacing fix:** The plan's timestamp formula `i * duration_sec / (n_frames - 1)` produces a last timestamp equal to `duration_sec` (e.g., 3.0s for a 3-frame 1-FPS video). `cv2.VideoCapture.read()` returns `False` for positions at or past the exact duration. Fixed by using `last_ts = (total_frames - 1) / fps` as the upper bound, which maps to the last valid frame position.

- **ImageEmbedding mock strategy:** Mocked `app.indexer.clip_pipeline.ImageEmbedding` at the module import level, not the instance. This prevents the 340 MB ONNX model from being downloaded at `CLIPPipeline.__init__()` time during tests, consistent with how `MockEmbedPipeline` bypasses EmbedPipeline in test_service.py.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed timestamp spacing to avoid seeking past end of video**
- **Found during:** Task 1 GREEN (VideoKeyframeExtractor implementation)
- **Issue:** Plan's formula `i * duration_sec / (n_frames - 1)` yields a last timestamp equal to `duration_sec` (exclusive bound). For a 3-frame 1-FPS video, this is 3.0s but the last frame is at 2.0s — `cv2.read()` returns False, yielding only 2 frames instead of 3.
- **Fix:** Replaced `duration_sec` with `last_ts = (total_frames - 1) / fps` as the upper bound. This maps the spacing to frame-index 0 through total_frames-1 rather than the exclusive duration.
- **Files modified:** `backend/app/indexer/video.py`
- **Verification:** `test_keyframe_count_short_clip` passes with 3 frames returned
- **Committed in:** `4dedd9d` (Task 1 GREEN commit)

---

**Total deviations:** 1 auto-fixed (Rule 1 - Bug)
**Impact on plan:** Fix was required for correctness — the frame count guarantee is a must_have truth in the plan. No scope creep.

## Issues Encountered
- Pre-existing `compose_file` pydantic validation error in `tests/auth/test_permissions.py` and `tests/indexer/test_router.py` — unrelated to this plan. All indexer unit tests (15 total including our 5) pass when `test_router.py` is excluded.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- `CLIPPipeline` and `VideoKeyframeExtractor` are production-ready
- Plan 14-03 (ImageExtractor dispatcher integration) can call `CLIPPipeline.upsert_image()` immediately
- Plan 14-04 (video indexing) can call `CLIPPipeline.upsert_video_keyframes()` immediately
- The `image_clips` Qdrant collection is created on first `CLIPPipeline` instantiation

---
*Phase: 14-image-video-pipeline*
*Completed: 2026-03-13*
