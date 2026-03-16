---
phase: 15-face-pipeline
plan: "03"
subsystem: indexer
tags: [clustering, hdbscan, face-pipeline, tdd, person-matching]
dependency_graph:
  requires: [Phase 15-01 (Person/FaceDetection ORM), Phase 15-02 (FacePipeline, face_embeddings Qdrant collection)]
  provides: [ClusteringService, HDBSCAN bulk clustering, Person row assignment from embeddings]
  affects: [15-04-face-router (POST /api/faces/cluster endpoint), 15-05-face-search]
tech_stack:
  added: []
  patterns: [TDD RED-GREEN cycle, precomputed cosine distance matrix for HDBSCAN, StaticPool in-memory SQLite fixtures]
key_files:
  created:
    - backend/app/indexer/cluster_service.py
    - backend/tests/indexer/test_cluster_service.py
  modified: []
decisions:
  - "HDBSCAN with min_cluster_size=3 requires >= 2 clusters with density contrast to assign labels — single isolated group returns all noise; tests use 2 groups of 3 to ensure reliable clustering"
  - "test_named_person_preserved_after_recluster uses 6 vectors (2 groups) not 3, because HDBSCAN needs relative density contrast between groups to identify cluster structure"
metrics:
  duration: "6 minutes"
  completed_date: "2026-03-16"
  tasks_completed: 2
  files_created: 1
  files_modified: 1
---

# Phase 15 Plan 03: ClusteringService — HDBSCAN Bulk Clustering Summary

**One-liner:** ClusteringService uses precomputed cosine distance matrix with scikit-learn HDBSCAN (metric='precomputed') to cluster all face_embeddings from Qdrant into Person rows, preserving existing name assignments via vector_id→person_id lookup.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 (RED) | Failing tests for ClusteringService (FACE-01, FACE-04) | d1d5fd5 | backend/tests/indexer/test_cluster_service.py |
| 2 (GREEN) | ClusteringService implementation + test fix | 9ffae7f | backend/app/indexer/cluster_service.py, backend/tests/indexer/test_cluster_service.py |

## Verification Results

- `cd backend && python -m uv run pytest tests/indexer/test_cluster_service.py -v` — all 3 tests PASS
- `cd backend && python -m uv run pytest tests/ -x -q` — 90 passed, 1 failed (pre-existing: test_router.py Qdrant connectivity)
- ClusteringService importable from `app.indexer.cluster_service`
- run() returns correct dict with "clusters" and "noise" keys
- Noise points (label=-1) produce no Person rows
- Alice's name="Alice" preserved after re-cluster run

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] HDBSCAN single-group behavior with min_cluster_size=3**
- **Found during:** Task 2 (GREEN — test_named_person_preserved_after_recluster)
- **Issue:** HDBSCAN requires relative density contrast between >= 2 clusters to assign labels. With only 3-4 tightly-packed points (one group), all points receive label=-1 (noise), regardless of how close they are. This is fundamental HDBSCAN behavior, not a code bug.
- **Fix:** Updated test_named_person_preserved_after_recluster to use 6 vectors (3 in Alice's cluster + 3 in an unknown cluster) so HDBSCAN has the density contrast needed to form clusters. The test still validates FACE-04 (name preservation) correctly.
- **Files modified:** backend/tests/indexer/test_cluster_service.py
- **Commit:** 9ffae7f

## Self-Check: PASSED

Files exist:
- backend/app/indexer/cluster_service.py: FOUND
- backend/tests/indexer/test_cluster_service.py: FOUND

Commits exist:
- d1d5fd5: FOUND
- 9ffae7f: FOUND
