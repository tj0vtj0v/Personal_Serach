---
phase: 15-face-pipeline
plan: "02"
subsystem: indexer
tags: [face-detection, arcface, insightface, qdrant, tdd, extr-08, face-04]
dependency_graph:
  requires: [Phase 15-01 (Person/FaceDetection ORM models), Phase 14 CLIPPipeline pattern]
  provides: [FacePipeline class, face_embeddings Qdrant collection, person_id ANN assignment]
  affects: [15-03-clustering, 15-04-indexer-wiring, 15-05-face-search]
tech_stack:
  added: [insightface==0.2.1 (binary wheel, Windows compatible)]
  patterns: [TDD RED/GREEN, mock insightface.app.FaceAnalysis inside __init__, in-memory SQLite StaticPool]
key_files:
  created:
    - backend/app/indexer/face_pipeline.py
  modified:
    - backend/tests/indexer/test_face_pipeline.py
    - backend/pyproject.toml
decisions:
  - "insightface pinned to ==0.2.1 — only version with binary wheel on Windows (0.7.3 requires MSVC C++ Build Tools)"
  - "insightface imported inside __init__ so tests can mock insightface.app.FaceAnalysis before instantiation"
  - "uuid5(NAMESPACE_URL, f'{file_id}:face:{i}') for deterministic Qdrant point IDs — same file+face always maps to same UUID"
  - "FACE_DET_THRESHOLD=0.5 and FACE_MATCH_THRESHOLD=0.45 controlled via env vars for tuning without code changes"
metrics:
  duration: "9 minutes"
  completed_date: "2026-03-16"
  tasks_completed: 2
  files_created: 1
  files_modified: 2
---

# Phase 15 Plan 02: FacePipeline Implementation Summary

**One-liner:** FacePipeline with InsightFace buffalo_l detects faces, filters by det_score threshold, upserts 512-dim ArcFace vectors to Qdrant face_embeddings, and assigns person_id via ANN lookup for FACE-04 re-index stability.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 (RED) | Failing tests for FacePipeline | 629c770 | backend/tests/indexer/test_face_pipeline.py, backend/pyproject.toml |
| 2 (GREEN) | FacePipeline implementation | cb7fee1 | backend/app/indexer/face_pipeline.py |

## Verification Results

- `python -m pytest tests/indexer/test_face_pipeline.py -v` — 4/4 tests PASS
- `python -m pytest tests/indexer/ tests/query/test_face_*.py -q` — 20 passed, 11 skipped (Wave 0 stubs for future plans)
- Pre-existing auth test failures (compose_file env var in AuthSettings) are unrelated to this plan

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] insightface not in pyproject.toml**
- **Found during:** Task 1 (RED phase)
- **Issue:** insightface was not listed as a dependency; tests failed with ModuleNotFoundError
- **Fix:** Added `insightface==0.2.1` to pyproject.toml; pinned to 0.2.1 because it is the only version with a pre-built binary wheel for Windows (all 0.3.x+ require MSVC C++ Build Tools to compile Cython extensions)
- **Files modified:** backend/pyproject.toml, uv.lock
- **Impact:** Production deployments on Linux (Docker) will be able to install insightface>=0.7.3 with the full buffalo_l model; the 0.2.1 pin is a Windows development environment constraint only

## Self-Check: PASSED

Files exist:
- backend/app/indexer/face_pipeline.py: FOUND
- backend/tests/indexer/test_face_pipeline.py (modified): FOUND
- backend/pyproject.toml (modified): FOUND

Commits exist:
- 629c770: FOUND
- cb7fee1: FOUND
