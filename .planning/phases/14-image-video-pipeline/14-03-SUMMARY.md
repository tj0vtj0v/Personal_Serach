---
phase: 14-image-video-pipeline
plan: "03"
subsystem: extraction
tags: [clip, image, video, mime-type, opencv, dispatcher, extractor]

# Dependency graph
requires:
  - phase: 14-01
    provides: Wave 0 stubs for CLIPPipeline and VideoKeyframeExtractor test targets
  - phase: 11-content-extraction-engine
    provides: ExtractionResult base type and ExtractorDispatcher pattern

provides:
  - ImageExtractor class returning correct image/ MIME type with empty chunks
  - VideoStubExtractor class returning correct video/ MIME type with empty chunks
  - IMAGE_EXTENSIONS and VIDEO_EXTENSIONS frozensets for routing
  - ExtractorDispatcher routing image and video extensions before unsupported fallback
  - opencv-python>=4.8.0 declared in pyproject.toml dependencies

affects:
  - 14-04-image-indexer-service
  - any plan depending on dispatcher routing image or video files

# Tech tracking
tech-stack:
  added:
    - opencv-python>=4.8.0 (pyproject.toml dependency, used by VideoKeyframeExtractor)
  patterns:
    - Stub extractor pattern: return correct MIME type + empty chunks; downstream pipeline handles actual processing
    - GIF treated as single-frame still image (not video); no animated GIF keyframing

key-files:
  created:
    - backend/app/extraction/image.py
  modified:
    - backend/app/extraction/dispatcher.py
    - backend/pyproject.toml

key-decisions:
  - "GIF is treated as a single-frame still image (not video) — animated GIF keyframing is out of scope per REQUIREMENTS.md"
  - "ImageExtractor and VideoStubExtractor return empty chunks — actual CLIP embedding and keyframe extraction done downstream by CLIPPipeline in IndexerService"
  - "mimetypes.guess_type() used for MIME detection with fallback to image/{ext} or video/{ext} for unknown extensions"

patterns-established:
  - "Stub extractor pattern: extractor only reports MIME type; CLIPPipeline in indexer handles the real work downstream"

requirements-completed:
  - EXTR-06
  - EXTR-07

# Metrics
duration: 15min
completed: 2026-03-13
---

# Phase 14 Plan 03: Image and Video Extraction Stub Summary

**ImageExtractor + VideoStubExtractor routing image/video files through ExtractorDispatcher with correct MIME types, enabling CLIPPipeline to receive these file types downstream**

## Performance

- **Duration:** ~15 min
- **Started:** 2026-03-13T15:27:00Z
- **Completed:** 2026-03-13T15:42:12Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments

- Created `backend/app/extraction/image.py` with `ImageExtractor`, `VideoStubExtractor`, `IMAGE_EXTENSIONS` (8 extensions), and `VIDEO_EXTENSIONS` (7 extensions)
- Extended `ExtractorDispatcher` to import and route image/video extensions before the unsupported-file fallback
- Added `opencv-python>=4.8.0` to `pyproject.toml` (required by `VideoKeyframeExtractor` from Plan 02)
- All 124 existing tests pass; the 1 pre-existing failure in `test_vector_db_provider.py` is unrelated to this plan

## Task Commits

Each task was committed atomically:

1. **Task 1: ImageExtractor and VideoStubExtractor in extraction/image.py** - `a96073d` (feat)
2. **Task 2: Extend ExtractorDispatcher + add opencv-python to pyproject.toml** - `a6f2556` (feat)

## Files Created/Modified

- `backend/app/extraction/image.py` - ImageExtractor, VideoStubExtractor, IMAGE_EXTENSIONS, VIDEO_EXTENSIONS
- `backend/app/extraction/dispatcher.py` - Added image/video imports, instantiation, and routing branches
- `backend/pyproject.toml` - Added opencv-python>=4.8.0 to dependencies

## Decisions Made

- GIF is treated as a single-frame still image (not video). Animated GIF keyframing is out of scope per REQUIREMENTS.md decision carried from plan objective.
- Both extractors return empty chunks — actual CLIP embedding and keyframe extraction is handled downstream by CLIPPipeline in IndexerService (Plan 04 dependency).
- `mimetypes.guess_type()` used for MIME detection with fallback construction (`image/{ext}` or `video/{ext}`) for extensions the stdlib doesn't recognize.

## Deviations from Plan

None — plan executed exactly as written. Both files (`image.py` and `dispatcher.py`) were already partially committed from a prior session; this execution completed the remaining Task 2 commit and verified all success criteria.

## Issues Encountered

None. The `test_vector_db_provider.py::test_memory_provider_upsert_and_search` failure is pre-existing (uses non-UUID string `'a'` as Qdrant point ID) and unrelated to image/video extraction changes.

## User Setup Required

None — no external service configuration required.

## Next Phase Readiness

- `ExtractorDispatcher.extract()` now returns `ExtractionResult` (not error) for `.jpg`, `.png`, `.gif`, `.mp4`, `.mkv`, and all other image/video extensions
- Plan 04 (`IndexerService` image routing) can now check `result.mime_type.startswith("image/")` and `startswith("video/")` to pass files to CLIPPipeline
- `opencv-python` is declared; `VideoKeyframeExtractor` (Plan 02) can import `cv2` without missing-dependency errors

---
*Phase: 14-image-video-pipeline*
*Completed: 2026-03-13*
