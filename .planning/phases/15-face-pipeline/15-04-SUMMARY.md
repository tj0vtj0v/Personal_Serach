---
phase: 15-face-pipeline
plan: 04
subsystem: indexer
tags: [insightface, face-pipeline, clip-pipeline, indexer, qdrant, arcface]

# Dependency graph
requires:
  - phase: 15-02
    provides: FacePipeline class with process_image() method in face_pipeline.py
  - phase: 15-03
    provides: ClusterService and FaceDetection/Person models
  - phase: 14-image-video-pipeline
    provides: CLIPPipeline wiring pattern and IndexerService with clip_pipeline kwarg

provides:
  - IndexerService with face_pipeline kwarg and Stage 5 face processing (images only; video frame deferral documented via TODO)
  - _make_indexer_service() wiring FacePipeline with production Qdrant + session
  - Both CLIPPipeline and FacePipeline now wired into the production indexer router

affects: [15-05-face-router, future-video-frame-face-detection]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "face_pipeline=None default in IndexerService preserves backward compat — mirrors clip_pipeline=None pattern from Phase 14"
    - "insightface import inside FacePipeline.__init__ enables mocking at class instantiation in tests"
    - "Stage 5 guard checks mime_type.startswith('image/') — same pattern as Stage 4 CLIP image guard"

key-files:
  created: []
  modified:
    - backend/app/indexer/service.py
    - backend/app/routers/indexer.py

key-decisions:
  - "face_pipeline=None default in IndexerService constructor — backward compat, mirrors clip_pipeline pattern from Phase 14"
  - "TODO(EXTR-08) comment documents video keyframe face detection deferral — VideoKeyframeExtractor deletes temp files after CLIP upsert so no paths available"
  - "Both CLIPPipeline and FacePipeline wired together in _make_indexer_service() — CLI and router now fully wired for production image+face indexing"

patterns-established:
  - "Stage N guard pattern: check self._pipeline is not None, then check mime_type prefix, then call pipeline method"

requirements-completed: [EXTR-08]

# Metrics
duration: 8min
completed: 2026-03-16
---

# Phase 15 Plan 04: FacePipeline Wired into IndexerService as Stage 5 Summary

**FacePipeline activated for production image indexing via face_pipeline kwarg in IndexerService and CLIPPipeline + FacePipeline both wired in _make_indexer_service()**

## Performance

- **Duration:** 8 min
- **Started:** 2026-03-16T15:24:31Z
- **Completed:** 2026-03-16T15:32:00Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments
- Added `face_pipeline: FacePipeline | None = None` kwarg to IndexerService with backward-compatible default
- Implemented Stage 5 block in `_process_file()` calling `self._face.process_image()` for image/* MIME types after CLIP stage
- Added TODO(EXTR-08) comment documenting video keyframe face detection deferral with clear explanation
- Wired both CLIPPipeline and FacePipeline into `_make_indexer_service()` — production indexer now performs CLIP + face embedding for every indexed image

## Task Commits

Each task was committed atomically:

1. **Task 1: Add face_pipeline kwarg to IndexerService and Stage 5 processing** - `721ef26` (feat)
2. **Task 2: Wire CLIPPipeline and FacePipeline into _make_indexer_service() factory** - `4815ada` (feat)

**Plan metadata:** (docs commit — see below)

## Files Created/Modified
- `backend/app/indexer/service.py` - Added FacePipeline import, face_pipeline kwarg, self._face storage, Stage 5 guard block with TODO comment
- `backend/app/routers/indexer.py` - Wired both CLIPPipeline and FacePipeline into _make_indexer_service(); added comment about insightface model download on first run

## Decisions Made
- Used the same `face_pipeline=None` default pattern as `clip_pipeline=None` in Phase 14 — all existing callers (tests, scheduler) require no changes
- TODO comment placed inline at Stage 5 in service.py clearly documents the EXTR-08 video frame gap and why it's deferred (VideoKeyframeExtractor deletes temp files)
- Imports for CLIPPipeline and FacePipeline placed inside `_make_indexer_service()` body (not at module top) — consistent with pre-existing lazy import pattern in that function, and avoids insightface loading at app startup before lifespan hardware detection runs

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
- `tests/indexer/test_router.py::test_manual_trigger` fails due to Qdrant not running on localhost:6333 — this is a pre-existing failure confirmed by checking git stash state before changes. The test hits `EmbedPipeline._ensure_collection()` synchronously inside `_make_indexer_service()`. All 138 tests that do not require a live Qdrant pass.

## User Setup Required

None - no external service configuration required beyond existing Qdrant setup (buffalo_l model downloads ~326 MB on first `FacePipeline` instantiation at runtime).

## Next Phase Readiness
- Stage 5 wired: every indexed image now generates ArcFace face embeddings and FaceDetection records
- 15-05 face router can be implemented (cluster endpoint, face search)
- EXTR-08 is satisfied for images; video frame face detection documents path forward via TODO

---
*Phase: 15-face-pipeline*
*Completed: 2026-03-16*
