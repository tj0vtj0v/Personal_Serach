---
phase: 14-image-video-pipeline
plan: 05
subsystem: api
tags: [fastapi, qdrant, clip, fastembed, image-search, tdd]

# Dependency graph
requires:
  - phase: 14-02
    provides: CLIPPipeline and image_clips Qdrant collection with 512-dim CLIP vectors
  - phase: 13-text-search-query-pipeline-frontend-wiring
    provides: PermissionFilteredQuery, get_current_user, module-level singleton pattern for query services
provides:
  - ImageQueryService with search_by_text() (QURY-05) and search_by_image() (QURY-06)
  - ImageSearchResult dataclass
  - image_router: POST /api/image-search, POST /api/image-search/similar, GET /api/image/serve
  - image_router mounted in main.py at /api prefix
affects:
  - 14-06
  - frontend image search UI

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Module-level _image_query_service singleton with _get_image_service() lazy init (matches query/router.py)
    - TDD RED-GREEN cycle with Wave 0 skip stubs replaced by real tests
    - run_in_threadpool wrapping synchronous fastembed/qdrant calls in async FastAPI endpoints
    - NamedTemporaryFile + os.unlink in finally block for safe temp file cleanup in multipart upload endpoint

key-files:
  created:
    - backend/app/query/image_service.py
    - backend/app/query/image_router.py
  modified:
    - backend/app/main.py
    - backend/tests/query/test_image_service.py
    - backend/tests/query/test_image_router.py

key-decisions:
  - "ImageQueryService uses TextEmbedding('Qdrant/clip-ViT-B-32-text') for text-to-image — NOT the 768-dim nomic-embed model used by QueryService"
  - "image_router imported as 'router as image_router' and mounted directly — not image_router.router (AttributeError guard)"
  - "Temp file for image upload written with delete=False then unlinked in finally — fastembed requires file paths not bytes"

patterns-established:
  - "CLIP text search: TextEmbedding(Qdrant/clip-ViT-B-32-text) produces 512-dim vectors matching image_clips collection"
  - "Image upload search: save multipart bytes to NamedTemporaryFile, pass path to ImageEmbedding, cleanup in finally"
  - "serve endpoint uses FileResponse with auth guard — no source filter (access scoped by search result inclusion)"

requirements-completed: [QURY-05, QURY-06]

# Metrics
duration: 10min
completed: 2026-03-13
---

# Phase 14 Plan 05: Image Query Service and Router Summary

**FastAPI image search endpoints (text-to-image + image-to-image) via 512-dim CLIP vectors against image_clips Qdrant collection, with auth-gated image serve endpoint**

## Performance

- **Duration:** ~10 min
- **Started:** 2026-03-13T15:50:00Z
- **Completed:** 2026-03-13T15:55:26Z
- **Tasks:** 2 (each with RED + GREEN TDD commits)
- **Files modified:** 5

## Accomplishments

- ImageQueryService: search_by_text() uses CLIP text encoder (512-dim), search_by_image() uses CLIP image encoder — both query image_clips collection with PermissionFilteredQuery source filter
- image_router: three endpoints (POST /image-search, POST /image-search/similar, GET /image/serve) with auth guards and source-level permission enforcement
- image_router mounted in main.py at /api prefix; all 4 Wave 0 skip stubs replaced with passing tests

## Task Commits

Each task was committed atomically:

1. **Task 1 RED: Failing tests for ImageQueryService** - `653a1c2` (test)
2. **Task 1 GREEN: Implement ImageQueryService** - `00f9eee` (feat)
3. **Task 2 RED: Failing tests for image_router** - `ae9e6e9` (test)
4. **Task 2 GREEN: Implement image_router + mount in main.py** - `8a5fca3` (feat)

**Plan metadata:** (docs commit follows)

_Note: TDD tasks have paired commits (test → feat)_

## Files Created/Modified

- `backend/app/query/image_service.py` - ImageQueryService with search_by_text() and search_by_image(), ImageSearchResult dataclass
- `backend/app/query/image_router.py` - FastAPI router: POST /image-search, POST /image-search/similar, GET /image/serve
- `backend/app/main.py` - Added image_router import and include_router at /api prefix
- `backend/tests/query/test_image_service.py` - Replaced Wave 0 skips with real tests (both pass)
- `backend/tests/query/test_image_router.py` - Replaced Wave 0 skips with real tests (both pass)

## Decisions Made

- ImageQueryService uses `TextEmbedding("Qdrant/clip-ViT-B-32-text")` for text queries — the existing 768-dim nomic-embed model would cause Qdrant 400 errors since image_clips stores 512-dim vectors.
- image_router is imported as `router as image_router` and mounted directly as `image_router` — writing `image_router.router` would raise AttributeError at startup.
- Multipart image upload saves to NamedTemporaryFile with `delete=False` then calls `os.unlink` in a finally block — fastembed's ImageEmbedding requires file paths, not bytes or PIL objects.

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None — no external service configuration required.

## Next Phase Readiness

- Image search query layer complete; frontend can now call POST /api/image-search with a text query and receive ranked image results
- POST /api/image-search/similar accepts multipart JPEG/PNG upload for visual similarity search
- GET /api/image/serve provides auth-gated image byte serving to work around browser file:// security restrictions
- Full test suite: 132 pass, 1 pre-existing unrelated failure in test_vector_db_provider.py (out of scope)

---
*Phase: 14-image-video-pipeline*
*Completed: 2026-03-13*
