---
phase: 14-image-video-pipeline
plan: 04
subsystem: indexer
tags: [clip, qdrant, fastembed, image, video, tdd, indexer]

requires:
  - phase: 14-02
    provides: CLIPPipeline with upsert_image / upsert_video_keyframes / upsert_extracted_image
  - phase: 14-03
    provides: ImageExtractor returning image/ MIME with empty chunks; VideoStubExtractor returning video/ MIME

provides:
  - IndexerService.__init__ accepts optional clip_pipeline: CLIPPipeline | None = None
  - _process_file() routes image/ MIME to CLIPPipeline.upsert_image()
  - _process_file() routes video/ MIME to CLIPPipeline.upsert_video_keyframes()
  - _process_file() calls upsert_extracted_image() for each item in result.extracted_images
  - Stage 4–5 stub comment replaced with real CLIP routing block (EXTR-06, EXTR-07)

affects:
  - 14-05
  - 14-06
  - indexer router (wiring CLIPPipeline into IndexerService constructor)

tech-stack:
  added: []
  patterns:
    - "Optional dependency injection for pipeline stages: clip_pipeline=None means stage is silently skipped"
    - "TDD: RED commit (failing test) then GREEN commit (passing implementation) per plan protocol"

key-files:
  created: []
  modified:
    - backend/app/indexer/service.py
    - backend/tests/indexer/test_service.py

key-decisions:
  - "clip_pipeline=None default preserves backward compatibility — existing IndexerService callers need no changes until router wires CLIPPipeline in"
  - "CLIP block placed after file_record is created/flushed so file_record.id is always available for embedding point IDs"
  - "extracted_images loop runs unconditionally inside the if self._clip block — handles PDFs/Office docs that are not image/ or video/ MIME type"

patterns-established:
  - "Optional pipeline stage injection: accept None, skip silently — used for incremental feature activation without breaking callers"

requirements-completed:
  - EXTR-06
  - EXTR-07

duration: 15min
completed: 2026-03-13
---

# Phase 14 Plan 04: IndexerService CLIP Wiring Summary

**CLIPPipeline injected into IndexerService Stage 4 via TDD — image/ routes to upsert_image(), video/ to upsert_video_keyframes(), extracted images per item; backward-compatible None default**

## Performance

- **Duration:** ~15 min
- **Started:** 2026-03-13T15:40:00Z
- **Completed:** 2026-03-13T15:55:03Z
- **Tasks:** 1 (TDD: RED + GREEN commits)
- **Files modified:** 2

## Accomplishments

- Replaced the `# Stages 4–5: CLIP/face — pass-through stubs` comment with real routing in `_process_file()`
- `IndexerService.__init__` now accepts `clip_pipeline: CLIPPipeline | None = None` — None means CLIP stage is silently skipped (backward-compatible with all existing callers)
- Added 4 new tests: `test_image_file_triggers_clip`, `test_video_file_triggers_clip_keyframes`, `test_extracted_images_trigger_clip_upsert`, `test_clip_skipped_when_none`
- All 9 indexer service tests pass; full suite 132 passed / 1 pre-existing failure (unrelated)

## Task Commits

Each TDD phase committed atomically:

1. **RED — test(14-04): add failing test for IndexerService CLIP wiring** - `773e93b`
2. **GREEN — feat(14-04): wire CLIPPipeline into IndexerService Stage 4** - `527b5d5`

**Plan metadata:** _(this SUMMARY commit)_

_Note: TDD task split into RED (test) and GREEN (implementation) commits per protocol._

## Files Created/Modified

- `backend/app/indexer/service.py` - Added CLIPPipeline import, optional `clip_pipeline` param to `__init__`, and real Stage 4 CLIP routing block in `_process_file()`
- `backend/tests/indexer/test_service.py` - Replaced skip stub with 4 real passing tests covering image routing, video routing, extracted_images loop, and None-guard

## Decisions Made

- `clip_pipeline=None` default: existing callers (router, integration tests) pass no CLIP arg and continue working unchanged until Phase 14 router wiring adds it.
- CLIP block placed after `file_record` is created and flushed — `file_record.id` must exist before CLIP methods are called since they embed the ID into Qdrant point IDs.
- `extracted_images` loop runs inside `if self._clip is not None` but outside the `if/elif` image/video branch — a PDF with extracted images but `application/pdf` MIME type still gets each embedded image upserted.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

One pre-existing test failure noted (not introduced by this plan):
- `tests/providers/test_vector_db_provider.py::test_memory_provider_upsert_and_search` — Qdrant local client rejects non-UUID string point IDs. This failure exists on HEAD before our changes and is out of scope for this plan. Logged as a deferred item.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Stage 4 CLIP routing is complete. The indexer pipeline will produce CLIP vectors when `clip_pipeline` is provided.
- Plan 14-05 (image query router) and 14-06 (router wiring) can now integrate CLIPPipeline into the IndexerService constructor in the FastAPI lifespan/dependency injection layer.
- No blockers.

---
*Phase: 14-image-video-pipeline*
*Completed: 2026-03-13*
