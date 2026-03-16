---
phase: 15-face-pipeline
plan: "01"
subsystem: database
tags: [schema, migration, orm, test-stubs, face-pipeline]
dependency_graph:
  requires: [Phase 14 image/video pipeline (file_id FK target)]
  provides: [persons table, face_detections table, Person ORM, FaceDetection ORM, Wave 0 test stubs]
  affects: [15-02-face-extraction, 15-03-clustering, 15-05-face-search]
tech_stack:
  added: []
  patterns: [pytest.mark.skip Wave 0 stubs, Alembic migration chain (0003 -> 0004)]
key_files:
  created:
    - backend/alembic/versions/0004_face_pipeline.py
    - backend/tests/indexer/test_face_pipeline.py
    - backend/tests/indexer/test_cluster_service.py
    - backend/tests/query/test_face_service.py
    - backend/tests/query/test_face_router.py
  modified:
    - backend/app/db/models.py
decisions:
  - "Wave 0 stubs use pytest.mark.skip (not xfail) — skipped tests exit 0 for CI, consistent with Phases 10-14 convention"
  - "FaceDetection.file is a one-way relationship — no face_detections backref on File to avoid circular complexity"
  - "confirmed column uses Integer (not Boolean) — SQLite has no native BOOL; 0/1 semantics match InsightFace convention"
metrics:
  duration: "4 minutes"
  completed_date: "2026-03-16"
  tasks_completed: 2
  files_created: 5
  files_modified: 1
---

# Phase 15 Plan 01: DB Schema Foundation + Wave 0 Stubs Summary

**One-liner:** Alembic migration 0004 creates persons/face_detections tables with FK constraints; Person and FaceDetection ORM models appended to models.py; 15 Wave 0 pytest.mark.skip stubs establish test targets for plans 15-02 through 15-05.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Alembic migration 0004 + ORM models (Person, FaceDetection) | e7f5c8c | backend/alembic/versions/0004_face_pipeline.py, backend/app/db/models.py |
| 2 | Wave 0 test stubs (four test files, all skipped) | 15eb329 | backend/tests/indexer/test_face_pipeline.py, backend/tests/indexer/test_cluster_service.py, backend/tests/query/test_face_service.py, backend/tests/query/test_face_router.py |

## Verification Results

- `alembic current` reports 0004 (head)
- Migration applies (0003 -> 0004) and reverts (-1) cleanly
- `from app.db.models import Person, FaceDetection` imports without error
- All 15 Wave 0 stubs run as SKIPPED with exit code 0
- Pre-existing test_router.py::test_manual_trigger failure (Qdrant connectivity) is unrelated to these changes

## Deviations from Plan

None — plan executed exactly as written.

Note: Plan frontmatter says 14 test stubs but the test files listed in the plan body total 15 tests (4+3+3+5). All 15 were created as specified.

## Self-Check: PASSED

Files exist:
- backend/alembic/versions/0004_face_pipeline.py: FOUND
- backend/app/db/models.py (modified): FOUND
- backend/tests/indexer/test_face_pipeline.py: FOUND
- backend/tests/indexer/test_cluster_service.py: FOUND
- backend/tests/query/test_face_service.py: FOUND
- backend/tests/query/test_face_router.py: FOUND

Commits exist:
- e7f5c8c: FOUND
- 15eb329: FOUND
