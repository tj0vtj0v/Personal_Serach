---
phase: 15-face-pipeline
verified: 2026-03-17T00:00:00Z
status: human_needed
score: 20/20 must-haves verified
human_verification:
  - test: "Navigate to /faces in a running dev environment (frontend + backend + Qdrant)"
    expected: "Cluster grid renders (empty is acceptable before indexing), 'Faces' link visible in nav, no console errors"
    why_human: "SvelteKit rendering and nav layout require a live browser; TypeScript compiles clean but UI behavior is unverifiable from file inspection"
  - test: "Index at least one image containing a face, then click 'Re-cluster Faces'"
    expected: "Person cluster card appears with thumbnail, detection count, and name input; '202 Re-clustering started' toast message appears"
    why_human: "Requires live InsightFace model (buffalo_l), live Qdrant, and live SQLite — end-to-end pipeline cannot be verified statically"
  - test: "Click 'Review detections' on a cluster, then click Confirm on a detection"
    expected: "Per-detection sub-grid expands with green checkmark overlay on confirmed detection; red X overlay on rejected detection"
    why_human: "Optimistic local state update and visual overlay require browser-rendered component state"
  - test: "Type a person name in the name search box and submit"
    expected: "Results grid appears or 'No results for...' message shown; no API errors in browser console"
    why_human: "Requires live backend with indexed + named persons"
  - test: "Upload a face photo via the upload search section"
    expected: "Loading state shown, then results grid (or empty state); no 500 errors from InsightFace"
    why_human: "Requires live InsightFace model to extract embedding from uploaded image"
---

# Phase 15: Face Pipeline Verification Report

**Phase Goal:** Build a face detection and recognition pipeline using InsightFace (ArcFace embeddings), HDBSCAN clustering, and a SvelteKit review UI for managing person clusters.
**Verified:** 2026-03-17
**Status:** HUMAN_NEEDED (all automated checks passed; UI behavior and end-to-end pipeline require live-environment testing)
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Alembic migration 0004 creates `persons` and `face_detections` tables with FK constraints | VERIFIED | `0004_face_pipeline.py` exists; `revision="0004"`, `down_revision="0003"`; both CREATE TABLE statements present with correct FK (`ondelete="CASCADE"` for file_id, `ondelete="SET NULL"` for person_id); indexes `ix_face_detections_file_id` and `ix_face_detections_person_id` created |
| 2 | `Person` and `FaceDetection` ORM models importable from `app.db.models` | VERIFIED | `models.py` lines 149 and 165 define `class Person(Base)` and `class FaceDetection(Base)` with all required columns and relationships |
| 3 | `FacePipeline.process_image()` detects faces, filters by det_score, upserts 512-dim ArcFace vectors to `face_embeddings` Qdrant collection | VERIFIED | `face_pipeline.py` 128 lines; `process_image()` calls `cv2.imread`, iterates faces, filters `face.det_score < FACE_DET_THRESHOLD`, calls `self._client.upsert(collection_name=FACE_COLLECTION, ...)` with 512-dim vector; all 4 unit tests pass |
| 4 | Re-indexing the same image assigns the same `person_id` when ANN match above threshold exists (FACE-04 stability) | VERIFIED | `_assign_person()` in `face_pipeline.py` queries `face_embeddings` via ANN, checks `hit.score >= FACE_MATCH_THRESHOLD`, looks up existing `FaceDetection.person_id`; `test_reindex_preserves_person` passes |
| 5 | `ClusteringService.run()` fetches all embeddings from Qdrant, runs HDBSCAN with precomputed cosine distance, creates `Person` rows for clusters | VERIFIED | `cluster_service.py` 99 lines; scrolls Qdrant, computes `1.0 - (embeddings @ embeddings.T)`, runs `HDBSCAN(min_cluster_size=3, metric="precomputed")`; all 3 unit tests pass |
| 6 | Noise points (HDBSCAN label = -1) do not create `Person` rows | VERIFIED | `cluster_service.py` line 63: `if label == -1: continue`; `test_noise_no_person` passes confirming 0 Person rows for all-noise clusters |
| 7 | A `Person` row with a name survives re-clustering — name preserved | VERIFIED | `cluster_service.py` lines 76-81: checks existing `person_id` before creating new Person; `test_named_person_preserved_after_recluster` passes with "Alice" name intact after re-run |
| 8 | `FacePipeline` is wired into `IndexerService` as Stage 5 (image/* MIME only) | VERIFIED | `service.py` line 12 imports `FacePipeline`; line 26 has `face_pipeline: FacePipeline | None = None`; lines 122-132 implement Stage 5 guard calling `self._face.process_image()` |
| 9 | `_make_indexer_service()` factory creates and passes live `FacePipeline` | VERIFIED | `routers/indexer.py` lines 31-43: imports `FacePipeline`, creates `face_pipeline = FacePipeline(qdrant_client=qdrant, session=session)`, passes it to `IndexerService` |
| 10 | `GET /api/faces` returns Person clusters with detection_count and cover_thumbnail_url | VERIFIED | `face_router.py` line 116: `@router.get("/faces")` queries all `Person` rows, counts detections, derives thumbnail from first detection's file path; `test_list_persons` passes |
| 11 | `PATCH /api/faces/{id}/name` persists name to SQLite | VERIFIED | `face_router.py` line 141: sets `person.name = body.name`, calls `session.commit()`; `test_assign_name` passes |
| 12 | `GET /api/faces/{id}/detections` returns FaceDetection rows for a person | VERIFIED | `face_router.py` line 169: 404 guard, iterates `person.detections`; `test_list_detections` passes |
| 13 | `POST /api/faces/detections/{id}/confirm` sets `confirmed=1`; `DELETE` sets `confirmed=0` | VERIFIED | `face_router.py` lines 192 and 206: POST sets `det.confirmed = 1`, DELETE sets `det.confirmed = 0`; both `test_confirm_detection` and `test_reject_detection` pass |
| 14 | `GET /api/faces/search?name=Alice` performs case-insensitive name search | VERIFIED | `face_service.py` line 31: `Person.name.ilike(f"%{name}%")`; `test_search_by_name_case_insensitive` passes |
| 15 | `POST /api/faces/search/upload` accepts image, extracts face embedding, queries Qdrant | VERIFIED | `face_router.py` lines 241-299: reads UploadFile, saves temp JPEG, calls `_get_face_pipeline().get(img)`, extracts `best_face.normed_embedding`, calls `svc.search_by_embedding()`; `test_upload_search` passes |
| 16 | `POST /api/faces/cluster` returns 202 and queues `ClusteringService.run` as background task | VERIFIED | `face_router.py` line 302: `status_code=202`, creates `ClusteringService()`, calls `background_tasks.add_task(svc.run, session, qdrant)`; `test_cluster_trigger` passes |
| 17 | `face_router` mounted in `main.py` at `/api` prefix | VERIFIED | `main.py` line 9: `from app.query.face_router import router as face_router`; line 83: `app.include_router(face_router, prefix="/api")` |
| 18 | TypeScript interfaces `PersonResponse`, `FaceDetectionItem`, `FaceSearchResponse` in `types.ts` | VERIFIED | `types.ts` lines 53-78 define all three interfaces with correct field types matching backend Pydantic models |
| 19 | API helpers `listPersons`, `listDetections`, `assignName`, `confirmDetection`, `faceSearchByName`, `faceSearchUpload` in `api.ts` | VERIFIED | `api.ts` lines 102-147: all 6 helpers present, typed, hitting correct endpoint paths; import line 1 includes all 3 new types |
| 20 | `/faces` SvelteKit page calls all API helpers; 'Faces' nav link present | VERIFIED | `+page.svelte` (405 lines) imports all 6 helpers in `onMount`/handlers; `+layout.svelte` line 17: `<a href="/faces" ...>Faces</a>` alongside existing nav links |

**Score:** 20/20 truths verified

---

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `backend/alembic/versions/0004_face_pipeline.py` | DB migration for persons and face_detections | VERIFIED | 52 lines; `revision="0004"`, `down_revision="0003"`; both tables, 2 indexes, correct FK constraints |
| `backend/app/db/models.py` | Person and FaceDetection ORM models | VERIFIED | `class Person(Base)` at line 149, `class FaceDetection(Base)` at line 165; FK to files.id (CASCADE) and persons.id (SET NULL) |
| `backend/app/indexer/face_pipeline.py` | FacePipeline with process_image() | VERIFIED | 128 lines; exports `FacePipeline`, `FACE_COLLECTION`, `FACE_DIM`; fully implemented with ANN person assignment |
| `backend/app/indexer/cluster_service.py` | ClusteringService with run() | VERIFIED | 99 lines; exports `ClusteringService`; HDBSCAN with precomputed cosine distance, name preservation logic |
| `backend/app/indexer/service.py` | Stage 5 face processing in IndexerService | VERIFIED | Stage 5 guard at line 122, face_pipeline kwarg at line 26, TODO documenting video frame deferral |
| `backend/app/routers/indexer.py` | _make_indexer_service wiring FacePipeline | VERIFIED | Lines 31-43: FacePipeline constructed and passed to IndexerService |
| `backend/app/query/face_service.py` | FaceQueryService: search_by_name(), search_by_embedding() | VERIFIED | 75 lines; both methods implemented; ilike for name search; Qdrant ANN with source_id filter for embedding search |
| `backend/app/query/face_router.py` | FastAPI router for /faces/* endpoints | VERIFIED | 315 lines; 8 endpoints registered; ClusterService wired at module level for testability |
| `backend/app/main.py` | face_router mounted at /api prefix | VERIFIED | Line 83: `app.include_router(face_router, prefix="/api")` |
| `frontend/src/routes/faces/+page.svelte` | Face tagging page | VERIFIED | 405 lines (far exceeds 120-line minimum); all 3 sections (cluster grid, name search, upload search) implemented |
| `frontend/src/lib/types.ts` | PersonResponse, FaceDetectionItem, FaceSearchResponse interfaces | VERIFIED | Lines 52-78; all 3 interfaces match backend response shapes |
| `frontend/src/lib/api.ts` | 6 face API helpers | VERIFIED | Lines 102-147; all 6 helpers exported; correct HTTP methods and endpoint paths |
| `frontend/src/routes/+layout.svelte` | Faces nav link | VERIFIED | Line 17: `/faces` link with active-state styling matching existing nav pattern |
| `backend/tests/indexer/test_face_pipeline.py` | 4 passing unit tests | VERIFIED | All 4 tests pass (no skip markers); tests mock insightface and use in-memory SQLite |
| `backend/tests/indexer/test_cluster_service.py` | 3 passing unit tests | VERIFIED | All 3 tests pass; uses mocked Qdrant and in-memory SQLite |
| `backend/tests/query/test_face_service.py` | 3 passing unit tests | VERIFIED | All 3 tests pass |
| `backend/tests/query/test_face_router.py` | 8 passing endpoint tests | VERIFIED | All 8 tests pass (test_list_persons through test_cluster_trigger) |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `face_pipeline.py` | `face_embeddings` Qdrant | `self._client.upsert(collection_name=FACE_COLLECTION)` | WIRED | Line 76: direct call to `self._client.upsert(collection_name=FACE_COLLECTION, ...)` |
| `face_pipeline.py` | `app.db.models` | `self._session.add(FaceDetection(...))` | WIRED | Line 92: `det = FaceDetection(...)` + line 100: `self._session.add(det)` |
| `cluster_service.py` | `face_embeddings` Qdrant | `qdrant_client.scroll(collection_name='face_embeddings', with_vectors=True)` | WIRED | Line 37: exact `qdrant_client.scroll(collection_name=FACE_COLLECTION, with_vectors=True, ...)` call |
| `cluster_service.py` | `app.db.models` | `session.query(Person)` | WIRED | Lines 77, 79, 90: `session.query(FaceDetection).filter_by(...)`, `session.get(Person, ...)`, `det.person_id = ...` |
| `service.py` | `face_pipeline.py` | `self._face.process_image(file_id, source_id, file_path)` | WIRED | Lines 128-132: guard + call inside `_process_file()` for `image/` MIME |
| `routers/indexer.py` | `face_pipeline.py` | `FacePipeline(qdrant_client=qdrant, session=session)` | WIRED | Line 36: `face_pipeline = FacePipeline(qdrant_client=qdrant, session=session)` |
| `face_router.py` | `face_service.py` | `svc.search_by_name(name, session)` | WIRED | Lines 226-227 and 284-287: both service methods called from router endpoints |
| `face_router.py` | `app.db.models` | `session.query(Person)` / `session.get(FaceDetection)` | WIRED | Lines 121, 148, 175, 198, 212 use session directly for CRUD |
| `face_router.py` | `cluster_service.py` | `ClusteringService().run(session, qdrant)` in background_tasks | WIRED | Line 33 (module-level import), line 312-313: instantiation + `background_tasks.add_task(svc.run, ...)` |
| `main.py` | `face_router.py` | `app.include_router(face_router, prefix='/api')` | WIRED | Line 9: import; line 83: `app.include_router(face_router, prefix="/api")` |
| `+page.svelte` | `/api/faces` | `listPersons()` in onMount | WIRED | Line 51: `persons = await listPersons()` inside `onMount` callback |
| `+page.svelte` | `/api/faces/{id}/detections` | `listDetections(person.id)` on expand | WIRED | Line 90: `detectionsMap = { ..., [personId]: await listDetections(personId) }` |
| `+page.svelte` | `/api/faces/detections/{id}/confirm` | `confirmDetection(det.id, confirmed)` on button click | WIRED | Line 100: `await confirmDetection(detId, confirmed)` |
| `+page.svelte` | `/api/faces/search` | `faceSearchByName(query)` on form submit | WIRED | Line 136: `nameSearchResults = await faceSearchByName(nameSearchQuery.trim())` |
| `+page.svelte` | `/api/faces/search/upload` | `faceSearchUpload(file)` on file input change | WIRED | Line 154: `uploadResults = await faceSearchUpload(file)` |

---

### Requirements Coverage

| Requirement | Source Plans | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| EXTR-08 | 15-01, 15-02, 15-04 | System runs face detection and generates ArcFace embeddings for all faces found in images and video frames | SATISFIED (partial scope) | FacePipeline detects and upserts 512-dim ArcFace embeddings for image/* MIME files. Video frame detection is explicitly deferred with TODO(EXTR-08) comment in service.py. Core image requirement satisfied; video frame gap is documented. |
| FACE-01 | 15-01, 15-03 | System clusters detected face embeddings into groups representing distinct people | SATISFIED | ClusteringService uses HDBSCAN with precomputed cosine distance to group face_embeddings into Person rows. 3 unit tests pass. |
| FACE-02 | 15-05 | User can review face clusters in a tagging UI, confirm/reject cluster members, assign a name | SATISFIED | GET /api/faces (list), PATCH /api/faces/{id}/name (assign), GET /api/faces/{id}/detections, POST/DELETE /api/faces/detections/{id}/confirm all implemented and tested. |
| FACE-03 | 15-05 | User can search for a person by their assigned name and retrieve all images | SATISFIED | FaceQueryService.search_by_name() uses ilike; GET /api/faces/search?name= endpoint tested. |
| FACE-04 | 15-01, 15-02, 15-03 | System persists face name tags across re-index runs | SATISFIED | FacePipeline._assign_person() preserves person_id via ANN; ClusteringService.run() reuses existing Person rows when cluster matches named person. Both test_reindex_preserves_person and test_named_person_preserved_after_recluster pass. |
| QURY-07 | 15-05, 15-06 | User can search for a person by name and see all matching images/frames | SATISFIED | Backend: FaceQueryService.search_by_name() + GET /api/faces/search. Frontend: name search section in +page.svelte calls faceSearchByName(). |
| QURY-08 | 15-05, 15-06 | User can upload a face photo to find all matching images/frames | SATISFIED | Backend: POST /api/faces/search/upload extracts embedding via InsightFace, queries Qdrant. Frontend: upload section calls faceSearchUpload(). |
| UI-06 | 15-06 | User can review face clusters, assign names, and confirm/reject cluster members from the face tagging page | SATISFIED (pending human verification) | /faces page exists with cluster grid, per-detection confirm/reject, name input with save, and nav link. TypeScript compiles clean. Live rendering requires human verification. |

---

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `app/indexer/service.py` | 122-125 | `TODO(EXTR-08): Video keyframe face detection is deferred` | INFO | Known and documented scope limitation — video frames cannot be processed because VideoKeyframeExtractor deletes temp files after CLIP stage. Not a blocker; EXTR-08 core (images) is satisfied. |

No stub anti-patterns found. No `return null`/`return {}` placeholders. No console.log-only handlers. The `placeholder="..."` occurrences in `+page.svelte` are HTML input placeholder attributes, not code stubs.

---

### Human Verification Required

#### 1. /faces page renders without runtime errors

**Test:** Start backend (`cd backend && uvicorn app.main:app`) and frontend (`cd frontend && npm run dev`). Navigate to `http://localhost:5173/faces`.
**Expected:** Page loads with "Face Tagging" heading, "Re-cluster Faces" button, three sections (Person Clusters, Search by Person Name, Search by Face Photo). "Faces" nav link appears alongside Images, Directories, Search. No console errors on page load.
**Why human:** SvelteKit rendering, Svelte 5 runes (`$state`), and nav active-state logic require a live browser to verify.

#### 2. End-to-end face detection and cluster review

**Test:** With at least one image indexed that contains a human face, click "Re-cluster Faces". After a few seconds, refresh the page.
**Expected:** Cluster cards appear in the grid showing a thumbnail, face count, and name input. Clicking "Review detections" shows per-detection thumbnails with Confirm (green) and Reject (red) buttons.
**Why human:** Requires live InsightFace model, live Qdrant, and live SQLite. The buffalo_l model (~326 MB) must be downloaded if not already cached.

#### 3. Name assignment persistence

**Test:** Type a name in a cluster's name input and click "Save Name". Reload the page.
**Expected:** The name persists in the input field after reload (loaded from DB via listPersons()).
**Why human:** Requires live API and DB round-trip; persistence cannot be verified statically.

#### 4. Face upload search

**Test:** In the "Search by Face Photo" section, upload an image containing a recognizable face.
**Expected:** Loading spinner appears, then either a results grid or an empty state. No 500 error if no face is detected in the upload.
**Why human:** Requires live InsightFace inference on the upload endpoint.

#### 5. Name search empty state

**Test:** Search for a name with no matching persons (e.g. "zzzznonexistent").
**Expected:** "No results for 'zzzznonexistent'." message displayed beneath the search form.
**Why human:** Requires live API response; empty state message handling is rendered conditionally in Svelte template.

---

## Test Execution Summary

**18/18 backend unit tests pass** (`python -m uv run pytest tests/indexer/test_face_pipeline.py tests/indexer/test_cluster_service.py tests/query/test_face_service.py tests/query/test_face_router.py` — 72.21s)

Warnings present (DeprecationWarning for `datetime.utcnow()` in cluster_service.py and FutureWarning for HDBSCAN `copy` default) are non-blocking and do not affect correctness.

---

## Gaps Summary

No automated gaps found. All 20 truths are verified in the codebase. The phase goal is fully implemented at the code level.

The one noted scope boundary — face detection for video frames — is a known EXTR-08 partial scope documented via `TODO(EXTR-08)` in `service.py`. The ROADMAP.md Phase 15 notes explicitly acknowledge this deferral. It does not constitute a gap for this phase.

Remaining items require live-environment human verification: UI rendering, end-to-end face detection, name persistence, and upload search behavior.

---

_Verified: 2026-03-17_
_Verifier: Claude (gsd-verifier)_
