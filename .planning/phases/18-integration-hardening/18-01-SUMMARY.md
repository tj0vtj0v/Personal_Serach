---
phase: 18-integration-hardening
plan: 01
subsystem: infra
tags: [docker, compose, insightface, onnxruntime, clip, face-detection, video-keyframes]

# Dependency graph
requires:
  - phase: 15-face-pipeline
    provides: FacePipeline.process_image() API and TODO(EXTR-08) deferral comment
  - phase: 14-image-video-pipeline
    provides: CLIPPipeline.upsert_video_keyframes() and VideoKeyframeExtractor
provides:
  - EXTR-08 resolved: video keyframe face detection fully implemented
  - compose.4070ti.yml backend env: RECOGNITION_BATCH_SIZE=100
  - compose.jetson.yml backend env: RECOGNITION_BATCH_SIZE=100 + INSIGHTFACE_MODEL=buffalo_sc
  - backend/Dockerfile: ARM64 vs amd64 onnxruntime conditional via TARGETPLATFORM ARG
  - stub-data.ts deleted from frontend (orphaned file removed)
  - upsert_video_keyframes returns tuple[list[str], list[str]] for caller-managed cleanup
affects: [18-02-smoke-test, 18-03-deployment]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "TARGETPLATFORM ARG in Dockerfile for platform-conditional pip installs"
    - "upsert_video_keyframes returns (point_ids, paths) tuple — caller owns temp file cleanup"

key-files:
  created: []
  modified:
    - frontend/src/lib/stub-data.ts  # DELETED
    - compose.4070ti.yml
    - compose.jetson.yml
    - backend/Dockerfile
    - backend/app/indexer/clip_pipeline.py
    - backend/app/indexer/service.py
    - backend/tests/indexer/test_clip_pipeline.py
    - backend/tests/indexer/test_service.py

key-decisions:
  - "upsert_video_keyframes return type changed to tuple[list[str], list[str]] — point_ids + keyframe_temp_paths; caller (service.py) is responsible for unlinking temp files after face processing"
  - "Dockerfile TARGETPLATFORM conditional uses /app/.venv/bin/pip after first uv sync (which creates .venv) — onnxruntime CPU installed on arm64 only; amd64 gets onnxruntime-gpu transitively"
  - "INSIGHTFACE_MODEL=buffalo_sc set in compose.jetson.yml — buffalo_sc is the lightweight CPU model required for Jetson (no ARM64 GPU wheel for onnxruntime)"
  - "Stage 5 keyframe cleanup always runs via separate loop outside face pipeline guard — ensures temp files unlinked regardless of face_pipeline=None"

patterns-established:
  - "Caller-owns-cleanup pattern: CLIPPipeline saves temp files and returns paths; IndexerService cleans up after downstream processing"

requirements-completed: []

# Metrics
duration: 4min
completed: 2026-03-18
---

# Phase 18 Plan 01: Integration Hardening — Config Gaps and EXTR-08 Summary

**Deleted orphaned stub-data.ts, added Surya/InsightFace env vars to compose files, added ARM64 Dockerfile conditional, and implemented EXTR-08 video-keyframe face detection via tuple return from upsert_video_keyframes**

## Performance

- **Duration:** 4 min
- **Started:** 2026-03-18T23:45:26Z
- **Completed:** 2026-03-18T23:49:26Z
- **Tasks:** 2
- **Files modified:** 8 (1 deleted + 7 modified)

## Accomplishments
- Deleted orphaned `frontend/src/lib/stub-data.ts` — confirmed no imports exist anywhere in frontend source tree
- Added `RECOGNITION_BATCH_SIZE=100` to `compose.4070ti.yml` backend environment (prevents OOM with 4070 Ti + Surya batch default of 256)
- Added `RECOGNITION_BATCH_SIZE=100` and `INSIGHTFACE_MODEL=buffalo_sc` to `compose.jetson.yml` backend environment (buffalo_sc required for CPU-only arm64 without onnxruntime-gpu wheel)
- Added `ARG TARGETPLATFORM` + arm64 conditional `pip install onnxruntime` in `backend/Dockerfile` (placed after first `uv sync` that creates `.venv`, before second `uv sync`)
- Implemented EXTR-08: changed `upsert_video_keyframes` to return `tuple[list[str], list[str]]` and updated `service.py` Stage 5 to call `face_pipeline.process_image()` for each keyframe path before unlinking
- All 35 vitest tests and 20 indexer pytest tests pass green

## Task Commits

Each task was committed atomically:

1. **Task 1: Delete stub-data.ts and fix compose + Dockerfile config gaps** - `d0356ab` (feat)
2. **Task 2: Implement EXTR-08 video-keyframe face detection** - `a8f5942` (feat)

_Note: Task 2 used TDD — tests written first (RED), then implementation (GREEN), combined in single feat commit_

## Files Created/Modified
- `frontend/src/lib/stub-data.ts` - DELETED (orphaned stub, no imports found)
- `compose.4070ti.yml` - Added `RECOGNITION_BATCH_SIZE=100` to backend environment block
- `compose.jetson.yml` - Added `RECOGNITION_BATCH_SIZE=100` and `INSIGHTFACE_MODEL=buffalo_sc` to backend environment block
- `backend/Dockerfile` - Added `ARG TARGETPLATFORM` and arm64/amd64 onnxruntime conditional after first `uv sync`
- `backend/app/indexer/clip_pipeline.py` - Changed `upsert_video_keyframes` return type to `tuple[list[str], list[str]]`; removed `os.unlink` inside loop; added `keyframe_paths` collection
- `backend/app/indexer/service.py` - Added `import os`; Stage 4 captures `_kf_paths` from tuple return; Stage 5 loops over `_kf_paths` calling `face_pipeline.process_image()`; always-runs cleanup loop after Stage 5
- `backend/tests/indexer/test_clip_pipeline.py` - Updated `test_upsert_video_keyframes` to unpack tuple; added `test_upsert_video_keyframes_empty`
- `backend/tests/indexer/test_service.py` - Updated `test_video_file_triggers_clip_keyframes` to set `return_value=([], [])`; added `test_video_keyframe_face_detection` and `test_video_keyframe_cleanup_without_face_pipeline`

## Decisions Made
- `upsert_video_keyframes` changed to `tuple[list[str], list[str]]` return type. This is the cleanest approach that avoids a global refactor — point_ids callers can unpack `_kf_point_ids, _kf_paths =` and only use what they need.
- Dockerfile TARGETPLATFORM conditional placed after the first `uv sync` so `.venv` already exists when `pip install onnxruntime` runs. On amd64, `onnxruntime-gpu` is pulled transitively so no conditional needed.
- Keyframe cleanup loop placed outside the `if self._face is not None:` guard — ensures temp files are always unlinked even when face pipeline is disabled.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
- Pre-existing test failures (5+ tests failing due to `COMPOSE_FILE=compose.yml` env variable bleeding into pydantic `AuthSettings.compose_file` — `extra_forbidden` validation error). These are pre-existing and unrelated to Phase 18 changes. Verified by running the same tests before restoring Task 2 changes. Logged to deferred items for investigation.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- All hardening gaps from Phase 18 research are resolved
- Ready for 18-02 smoke test: hardware pipeline validation against real GPU/Jetson hardware
- EXTR-08 is fully implemented — no more deferred video keyframe face detection

## Self-Check: PASSED

- stub-data.ts: DELETED (correct)
- compose.4070ti.yml: present, contains RECOGNITION_BATCH_SIZE=100
- compose.jetson.yml: present, contains RECOGNITION_BATCH_SIZE=100 and INSIGHTFACE_MODEL=buffalo_sc
- backend/Dockerfile: present, contains TARGETPLATFORM conditional
- clip_pipeline.py: present
- service.py: present
- 18-01-SUMMARY.md: present
- Commit d0356ab: FOUND
- Commit a8f5942: FOUND

---
*Phase: 18-integration-hardening*
*Completed: 2026-03-18*
