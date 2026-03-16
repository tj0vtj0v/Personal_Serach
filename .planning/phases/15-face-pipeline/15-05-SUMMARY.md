---
phase: 15-face-pipeline
plan: "05"
subsystem: query
tags: [face-search, face-tagging, rest-api, tdd, qury-07, qury-08, face-02, face-03]
dependency_graph:
  requires: [15-02 (FacePipeline, face_embeddings Qdrant collection), 15-03 (ClusteringService), Phase 14 image_router pattern]
  provides: [FaceQueryService, face_router, /api/faces/* endpoints]
  affects: [frontend face tagging UI (future), face search integration]
tech_stack:
  added: []
  patterns: [TDD RED/GREEN, module-level lazy singleton (_face_service, _face_pipeline_app), FastAPI BackgroundTasks for cluster trigger]
key_files:
  created:
    - backend/app/query/face_service.py
    - backend/app/query/face_router.py
  modified:
    - backend/app/main.py
    - backend/tests/query/test_face_service.py
    - backend/tests/query/test_face_router.py
decisions:
  - "ClusteringService imported at module level in face_router.py — required for patch('app.query.face_router.ClusteringService') in tests; local import inside function body is not patchable at the module attribute level"
  - "_get_face_pipeline() defined in face_router (not imported from indexer) — provides module-level singleton for lazy InsightFace load without depending on FacePipeline session constructor"
metrics:
  duration: "10 minutes"
  completed_date: "2026-03-16"
  tasks_completed: 2
  files_created: 2
  files_modified: 3
---

# Phase 15 Plan 05: FaceQueryService + face_router Summary

**One-liner:** FaceQueryService with ilike name search and Qdrant ANN embedding search; face_router exposes 8 REST endpoints for cluster listing, name assignment, detection confirm/reject, name search, upload search, and cluster re-trigger; mounted in main.py at /api prefix.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 (RED) | Failing tests for FaceQueryService and face_router | a6648f2 | backend/tests/query/test_face_service.py, backend/tests/query/test_face_router.py |
| 2 (GREEN) | FaceQueryService + face_router implementation + main.py mount | 2d3887f | backend/app/query/face_service.py, backend/app/query/face_router.py, backend/app/main.py |

## Verification Results

- `python -m pytest tests/query/test_face_service.py tests/query/test_face_router.py -v` — 11/11 PASS
- `python -m pytest tests/ -q --ignore=tests/indexer/test_router.py --ignore=tests/providers/test_vector_db_provider.py` — all pass (2 pre-existing failures excluded: Qdrant connectivity and memory provider, both unrelated to this plan)
- Route inspection: `/faces`, `/faces/{person_id}/name`, `/faces/{person_id}/detections`, `/faces/detections/{detection_id}/confirm` (POST + DELETE), `/faces/search`, `/faces/search/upload`, `/faces/cluster` all registered

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] ClusteringService imported at module level (not locally) to enable patching**
- **Found during:** Task 2 (GREEN — test_cluster_trigger failed with AttributeError)
- **Issue:** Plan specified `from app.indexer.cluster_service import ClusteringService` inside the function body. Python's `unittest.mock.patch` can only patch names that are module-level attributes. A locally-imported name is not patchable as `app.query.face_router.ClusteringService`.
- **Fix:** Moved `from app.indexer.cluster_service import ClusteringService` to module-level imports in face_router.py; removed the redundant local import inside `trigger_clustering()`.
- **Files modified:** backend/app/query/face_router.py
- **Impact:** None — behavior identical; ClusteringService is now patchable in tests.

## Self-Check: PASSED

Files exist:
- backend/app/query/face_service.py: FOUND
- backend/app/query/face_router.py: FOUND
- backend/app/main.py (modified): FOUND
- backend/tests/query/test_face_service.py (modified): FOUND
- backend/tests/query/test_face_router.py (modified): FOUND

Commits exist:
- a6648f2: FOUND
- 2d3887f: FOUND
