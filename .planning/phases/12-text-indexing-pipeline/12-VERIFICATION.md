---
phase: 12-text-indexing-pipeline
verified: 2026-03-12T09:00:00Z
status: passed
score: 18/18 must-haves verified
gaps: []
---

# Phase 12: Text Indexing Pipeline Verification Report

**Phase Goal:** Implement the text indexing pipeline — a background service that discovers local files, extracts text, embeds content, and stores vectors in Qdrant for semantic search.
**Verified:** 2026-03-12T09:00:00Z
**Status:** passed
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Test suite for the indexer package exists and all tests pass (0 skipped) | ✓ VERIFIED | `pytest tests/indexer/ -q` → 11 passed, 0 skipped, 0 failed |
| 2 | apscheduler>=3.11,<4.0 is in pyproject.toml dependencies | ✓ VERIFIED | `"apscheduler>=3.11,<4.0"` present in `[project.dependencies]` |
| 3 | qdrant-client[fastembed] extra is activated in pyproject.toml | ✓ VERIFIED | `"qdrant-client[fastembed]>=1.17.0"` present in `[project.dependencies]` |
| 4 | LocalSourceConnector.discover() returns all non-excluded files under the source path | ✓ VERIFIED | `test_local_discover` passes — 3 files discovered from `file_tree` fixture |
| 5 | Source.hostname is set to socket.gethostname() on the first discover() call | ✓ VERIFIED | `test_hostname_stamped` passes — connector stamps hostname when None |
| 6 | Source.hostname is not overwritten if already set | ✓ VERIFIED | `test_hostname_not_overwritten` passes — "existing-host" preserved |
| 7 | EmbedPipeline generates deterministic UUIDs using uuid5(NAMESPACE_URL, f"{file_id}:{chunk_index}") | ✓ VERIFIED | `embedding.py` line 62: `str(uuid.uuid5(uuid.NAMESPACE_URL, f"{file_id}:{chunk_index}"))` |
| 8 | No raw text appears in any Qdrant payload (INDX-02) | ✓ VERIFIED | `test_no_raw_content_in_db` passes; `assert "text" not in payload` enforced in `upsert_chunk()` |
| 9 | QdrantVectorDBProvider.upsert() uses the provided ids parameter (not uuid4) | ✓ VERIFIED | `qdrant.py` line 19: `PointStruct(id=ids[i], ...)` — uuid4 bug fixed |
| 10 | IndexerService.run_source() orchestrates full 9-stage pipeline end-to-end | ✓ VERIFIED | `test_full_pipeline` passes; service.py wires connector → extractor → embed → Chunk rows |
| 11 | Unchanged files (mtime same) are skipped — embed step not called | ✓ VERIFIED | `test_incremental_skip` passes; mock_extractor.extract.assert_not_called() passes |
| 12 | Clock-drift files (mtime changed, hash same) update mtime but do not re-embed | ✓ VERIFIED | `test_clock_drift` passes; mtime updated, zero embed calls |
| 13 | Re-indexing deletes old Chunk rows before creating new ones | ✓ VERIFIED | `service.py` line 92: `session.query(Chunk).filter_by(file_id=...).delete()` before new chunks |
| 14 | APScheduler BackgroundScheduler registers an interval job with INDEX_INTERVAL_HOURS | ✓ VERIFIED | `test_scheduler_job_registered` passes; job.id == "index_all_sources", trigger type contains "interval" |
| 15 | Scheduler starts and stops without thread leaks | ✓ VERIFIED | `test_scheduler_starts_and_stops` passes |
| 16 | POST /api/index/run returns 202 Accepted immediately | ✓ VERIFIED | `test_manual_trigger` passes; status_code == 202, data["status"] == "accepted" |
| 17 | GET /api/index/status returns per-source last_run, processed, skipped, errors, is_running | ✓ VERIFIED | `test_status_endpoint` passes; all six keys validated |
| 18 | APScheduler BackgroundScheduler starts with app lifespan and stops cleanly on shutdown | ✓ VERIFIED | `main.py`: `_scheduler.start()` in lifespan, `shutdown(wait=False)` in finally with try/except guard |

**Score:** 18/18 truths verified

---

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `backend/tests/indexer/__init__.py` | Package marker for pytest collection | ✓ VERIFIED | Exists; empty file |
| `backend/tests/indexer/conftest.py` | Shared fixtures: db_session (StaticPool), mock providers, sample records, file_tree | ✓ VERIFIED | 98 lines; all 6 fixtures present; StaticPool in-memory SQLite |
| `backend/tests/indexer/test_service.py` | 4 tests for INDX-01, INDX-02, INDX-05 | ✓ VERIFIED | 176 lines; 4 tests, 0 skips, all pass |
| `backend/tests/indexer/test_connector.py` | 3 tests for SRCS-01, SRCS-03 | ✓ VERIFIED | 52 lines; 3 tests (includes bonus test_hostname_not_overwritten), all pass |
| `backend/tests/indexer/test_scheduler.py` | 2 tests for INDX-04 | ✓ VERIFIED | 43 lines; 2 tests, all pass |
| `backend/tests/indexer/test_router.py` | 2 tests for INDX-03, INDX-06 | ✓ VERIFIED | 53 lines; 2 tests, all pass |
| `backend/app/indexer/__init__.py` | Package exports: LocalSourceConnector, EmbedPipeline, IndexerService, build_scheduler, IndexRunStatus, status_registry | ✓ VERIFIED | All 6 exports present in `__all__` |
| `backend/app/indexer/connector.py` | LocalSourceConnector class | ✓ VERIFIED | `class LocalSourceConnector` with hostname-stamping logic |
| `backend/app/indexer/embedding.py` | EmbedPipeline class — dense + BM25 sparse upsert with deterministic IDs | ✓ VERIFIED | `class EmbedPipeline`; uuid5 IDs, SparseVector, Modifier.IDF, INDX-02 assertion |
| `backend/app/indexer/service.py` | IndexerService class — full 9-stage pipeline orchestration | ✓ VERIFIED | `class IndexerService`; run_source(), run_all_sources(), _process_file(), _needs_reindex() |
| `backend/app/indexer/scheduler.py` | build_scheduler() — APScheduler 3.x BackgroundScheduler factory | ✓ VERIFIED | `def build_scheduler()` with interval trigger and INDEX_INTERVAL_HOURS env var |
| `backend/app/indexer/status.py` | IndexRunStatus dataclass — in-memory per-source status tracking | ✓ VERIFIED | `@dataclass class IndexRunStatus`; `status_registry: dict[int, IndexRunStatus] = {}` |
| `backend/app/routers/indexer.py` | FastAPI router with POST /index/run, POST /index/run/{source_id}, GET /index/status | ✓ VERIFIED | `router = APIRouter`; all 3 endpoints present with BackgroundTasks |
| `backend/app/main.py` | Updated lifespan: starts APScheduler; includes indexer router at /api prefix | ✓ VERIFIED | `_scheduler.start()` in lifespan; `app.include_router(indexer_router.router, prefix="/api")` |
| `backend/app/providers/vector_db/qdrant.py` | Fixed upsert() using provided ids parameter | ✓ VERIFIED | `PointStruct(id=ids[i], ...)` — deterministic IDs, no uuid4 |
| `backend/pyproject.toml` | apscheduler>=3.11,<4.0 and qdrant-client[fastembed]>=1.17.0 in dependencies | ✓ VERIFIED | Both entries present; apscheduler 3.11.2 and fastembed importable |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `conftest.py` | `app.db.models` | StaticPool in-memory SQLite session fixture | ✓ WIRED | `from sqlalchemy.pool import StaticPool`; `poolclass=StaticPool` in `db_session` fixture |
| `connector.py` | `app.crawl.scanner` | `FileScanner` instantiation + `compute_hash` import | ✓ WIRED | `from app.crawl.scanner import FileScanner`; `FileScanner(exclusions=list(DEFAULT_EXCLUSIONS))` used in `discover()` |
| `embedding.py` | `qdrant_client` | `SparseVector` in PointStruct for hybrid upsert | ✓ WIRED | `from qdrant_client.models import ... PointStruct, SparseVector`; used in `upsert_chunk()` |
| `embedding.py` | `fastembed.SparseTextEmbedding` | Qdrant/bm25 model for BM25 sparse embedding | ✓ WIRED | `from fastembed import SparseTextEmbedding`; `SparseTextEmbedding(model_name="Qdrant/bm25")` in `__init__` |
| `service.py` | `app.extraction.dispatcher` | `ExtractorDispatcher.extract(path)` → `ExtractionResult` | ✓ WIRED | `from app.extraction import ExtractorDispatcher, ExtractionResult`; `self._extractor.extract(file_path)` called in `_process_file()` |
| `service.py` | `connector.py` | `LocalSourceConnector(source, session).discover()` | ✓ WIRED | `from app.indexer.connector import LocalSourceConnector`; instantiated and `.discover()` called in `run_source()` |
| `service.py` | `embedding.py` | `EmbedPipeline.upsert_chunk(file_id, chunk_index, text, payload)` | ✓ WIRED | `from app.indexer.embedding import EmbedPipeline`; `self._embed.upsert_chunk(...)` in `_process_file()` |
| `service.py` | `app.db.models` | DELETE chunks WHERE file_id before writing new Chunk rows | ✓ WIRED | `session.query(Chunk).filter_by(file_id=file_record.id).delete()` |
| `scheduler.py` | `apscheduler.schedulers.background` | `BackgroundScheduler` with interval trigger (3.x) | ✓ WIRED | `from apscheduler.schedulers.background import BackgroundScheduler`; `trigger="interval"` |
| `routers/indexer.py` | `service.py` | `BackgroundTasks` to run `run_all_sources()` without blocking | ✓ WIRED | `background_tasks.add_task(service.run_all_sources)` in `trigger_full_index()` |
| `routers/indexer.py` | `status.py` | `status_registry` dict read for GET /index/status | ✓ WIRED | `from app.indexer.status import status_registry`; `[status.to_dict() for status in status_registry.values()]` |
| `main.py` | `scheduler.py` | `build_scheduler()` in lifespan; `shutdown()` on exit | ✓ WIRED | `from app.indexer.scheduler import build_scheduler`; `_scheduler = build_scheduler(_scheduled_index_all)` in lifespan |

---

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|----------|
| INDX-01 | 12-01, 12-03 | Indexer service runs the full 9-stage pipeline | ✓ SATISFIED | `IndexerService.run_source()` orchestrates discovery → extraction → embed → Chunk persistence; `test_full_pipeline` passes |
| INDX-02 | 12-01, 12-02, 12-03 | DB stores metadata + vector refs only — no raw content | ✓ SATISFIED | Payload assertion in `upsert_chunk()`; Chunk model has no text/content fields; `test_no_raw_content_in_db` passes |
| INDX-03 | 12-01, 12-04 | User can trigger a manual index run via API | ✓ SATISFIED | `POST /api/index/run` returns 202; `POST /api/index/run/{source_id}` returns 202; `test_manual_trigger` passes |
| INDX-04 | 12-01, 12-03, 12-04 | Indexer runs on configurable schedule (APScheduler) | ✓ SATISFIED | `build_scheduler()` with `INDEX_INTERVAL_HOURS` env var; started in FastAPI lifespan; both scheduler tests pass |
| INDX-05 | 12-01, 12-03 | Incremental indexing — only processes changed files | ✓ SATISFIED | mtime fast-path + hash clock-drift in `_needs_reindex()`; `test_incremental_skip` and `test_clock_drift` pass |
| INDX-06 | 12-01, 12-04 | Indexer exposes health/status endpoint | ✓ SATISFIED | `GET /api/index/status` returns per-source: source_id, is_running, last_run, processed, skipped, errors; `test_status_endpoint` passes |
| SRCS-01 | 12-01, 12-02 | Indexer can index files from local filesystem via LocalSourceConnector | ✓ SATISFIED | `LocalSourceConnector.discover()` uses `FileScanner`; `test_local_discover` passes with 3 files |
| SRCS-03 | 12-01, 12-02 | Each source records hostname for per-machine tracking | ✓ SATISFIED | `connector.py` stamps `socket.gethostname()` when `hostname is None`; `test_hostname_stamped` passes |

All 8 requirements confirmed satisfied. No orphaned requirements found.

---

### Anti-Patterns Found

No blockers or warnings detected. Scan results:

- No TODO/FIXME/HACK/PLACEHOLDER comments in any implementation file
- No empty implementations (`return null`, `return {}`, `return []`)
- No remaining `pytest.mark.skip` markers in any test file (all stubs were un-skipped by Plan 04)
- One minor info item: `datetime.utcnow()` deprecation warning in `service.py` line 57 — Python 3.12 recommends `datetime.now(datetime.UTC)`. Not a blocker; no behavioral impact.

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `backend/app/indexer/service.py` | 57 | `datetime.utcnow()` (deprecated in Python 3.12) | ℹ️ Info | No behavioral impact; deprecation warning only |

---

### Human Verification Required

None. All phase goals are verifiable programmatically and confirmed by passing tests.

The following items are noted as inherently needing a live environment for full production validation (not blocking for this phase):

1. **Live Qdrant hybrid collection creation** — EmbedPipeline's `_ensure_collection()` requires a running Qdrant instance to fully validate dense + BM25 sparse collection creation with `Modifier.IDF`. Tests mock this correctly; production verification requires a live service.

2. **Scheduled job execution in production** — APScheduler's interval trigger behavior at 24-hour intervals can only be observed in a long-running production deployment.

---

### Summary

Phase 12 goal is fully achieved. The text indexing pipeline is implemented as a background service with:

- **Discovery:** `LocalSourceConnector` uses `FileScanner` to find eligible local files and stamps the source hostname on first run (SRCS-01, SRCS-03)
- **Extraction:** `IndexerService` delegates to `ExtractorDispatcher` from Phase 11 (INDX-01)
- **Embedding:** `EmbedPipeline` generates dense + BM25 sparse vectors with deterministic uuid5 point IDs and enforces no-raw-text in payloads (INDX-02)
- **Incremental logic:** mtime fast-path + SHA-256 hash clock-drift detection prevents redundant re-embedding (INDX-05)
- **Scheduling:** APScheduler 3.x `BackgroundScheduler` with `INDEX_INTERVAL_HOURS` env var, wired into FastAPI lifespan (INDX-04)
- **API endpoints:** POST /api/index/run, POST /api/index/run/{source_id}, GET /api/index/status — all returning correct status codes and response shapes (INDX-03, INDX-06)
- **QdrantVectorDBProvider bug fix:** `upsert()` now uses provided ids instead of non-deterministic uuid4()

All 8 requirement IDs (INDX-01 through INDX-06, SRCS-01, SRCS-03) are satisfied. All 11 tests pass. All 8 commits from the 4 plans are verified in git history. No stubs, no orphaned code, no broken wiring.

---

_Verified: 2026-03-12T09:00:00Z_
_Verifier: Claude (gsd-verifier)_
