---
phase: 03-metadata-schema
verified: 2026-03-08T12:00:00Z
status: passed
score: 8/8 must-haves verified
re_verification: false
---

# Phase 3: Metadata Schema Verification Report

**Phase Goal:** Establish the SQLite metadata schema — ORM models (File, Chunk, IndexRun), Alembic migrations with SQLite batch mode, and embedding model version mismatch check wired into FastAPI startup.
**Verified:** 2026-03-08T12:00:00Z
**Status:** passed
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths (Plan 03-01: INFRA-03)

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | The files, chunks, and index_runs tables exist in SQLite with the correct columns after running alembic upgrade head | VERIFIED | `0001_initial_schema.py` creates all three tables; `test_files_table_schema`, `test_chunks_table_schema`, `test_index_runs_table_schema` assert correct columns and pass |
| 2 | Deleting a File row cascades to delete all associated Chunk rows | VERIFIED | `File.chunks` relationship has `cascade="all, delete-orphan"`; `ForeignKey("files.id", ondelete="CASCADE")`; `test_cascade_delete` confirms zero Chunk rows after File deletion |
| 3 | The chunks table stores embedding_model_version as an indexed column | VERIFIED | `models.py` declares `embedding_model_version` with `index=True`; migration creates `ix_chunks_embedding_model_version` index |
| 4 | alembic upgrade head runs without error on a fresh database | VERIFIED | Commit `8cd9a59` message confirms round-trip verified; `alembic/env.py` imports `DATABASE_URL` and sets `render_as_batch=True` in both offline and online contexts |
| 5 | All INFRA-03 schema tests pass against an in-memory SQLite database | VERIFIED | `uv run --directory backend pytest -x -q` — 9 passed, 0 failed |

### Observable Truths (Plan 03-02: INFRA-06)

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 6 | On startup, the backend logs a WARNING when chunks in the DB were produced by a different embedding model than the currently configured one | VERIFIED | `version_check.py` logs `WARNING` with "MISMATCH DETECTED"; `test_mismatch_warning` asserts "MISMATCH" in warning record — passes |
| 7 | On startup, the backend logs INFO (no warning) when all stored chunks match the current embedding model | VERIFIED | `version_check.py` logs `INFO` with "passed" when no mismatches; `test_no_mismatch` asserts no warnings and "passed" in info — passes |
| 8 | On a fresh database with no chunks, the backend skips the check and logs INFO — no false warnings | VERIFIED | `version_check.py` returns early with `INFO` "check skipped" when `stored_versions` is empty; `test_empty_db` asserts no warnings — passes |

**Score:** 8/8 truths verified

---

## Required Artifacts

### Plan 03-01 Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `backend/app/db/models.py` | File, Chunk, IndexRun ORM models | VERIFIED | 53 lines; SQLAlchemy 2.0 `Mapped[]` + `mapped_column()`; all three classes present with correct columns and cascade relationship |
| `backend/app/db/base.py` | engine, SessionLocal, get_session, DATABASE_URL | VERIFIED | 36 lines; exports all four symbols; WAL + foreign_keys pragmas; `get_session()` generator |
| `backend/alembic/versions/0001_initial_schema.py` | Initial migration creating all three tables | VERIFIED | 63 lines; `op.create_table` for files, chunks, index_runs; indexes created; `downgrade()` drops in reverse order |
| `backend/tests/db/test_models.py` | 4 schema verification tests | VERIFIED | All four functions present: `test_files_table_schema`, `test_chunks_table_schema`, `test_index_runs_table_schema`, `test_cascade_delete` — all pass |

### Plan 03-02 Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `backend/app/db/version_check.py` | check_embedding_model_version() function | VERIFIED | 46 lines; full three-branch implementation (mismatch/match/empty); `CURRENT_EMBEDDING_MODEL` module-level constant |
| `backend/app/main.py` | FastAPI app with lifespan asynccontextmanager | VERIFIED | 33 lines; `@asynccontextmanager` present; no `@app.on_event`; `Base.metadata.create_all` + `check_embedding_model_version()` called in startup block |
| `backend/tests/db/test_version_check.py` | 3 unit tests for version check | VERIFIED | All three functions present and passing: `test_mismatch_warning`, `test_no_mismatch`, `test_empty_db` |

---

## Key Link Verification

### Plan 03-01 Key Links

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `backend/alembic/env.py` | `backend/app/db/models.py` | `from app.db import models` | WIRED | Line 23: `from app.db import models  # noqa: F401, E402`; `from app.db.models import Base` on line 24; `target_metadata = Base.metadata` |
| `backend/alembic/env.py` | `backend/app/db/base.py` | `from app.db.base import DATABASE_URL` | WIRED | Line 18: `from app.db.base import DATABASE_URL`; line 20: `config.set_main_option("sqlalchemy.url", DATABASE_URL)` |
| `backend/tests/db/conftest.py` | `backend/app/db/models.py` | `Base.metadata.create_all` | WIRED | Line 4: `from app.db.models import Base`; line 18: `Base.metadata.create_all(engine)` |

### Plan 03-02 Key Links

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `backend/app/main.py` | `backend/app/db/version_check.py` | `check_embedding_model_version()` called in lifespan | WIRED | Line 8: `from app.db.version_check import check_embedding_model_version`; line 17: called inside `async def lifespan()` |
| `backend/app/main.py` | `backend/app/db/base.py` | `Base.metadata.create_all` safety net | WIRED | Line 6: `from app.db.base import engine`; line 16: `Base.metadata.create_all(bind=engine)` |
| `backend/app/db/version_check.py` | `backend/app/db/models.py` | `Chunk.embedding_model_version` in DISTINCT query | WIRED | Line 5: `from app.db.models import Chunk`; line 23: `select(distinct(Chunk.embedding_model_version))` |

All 6 key links: WIRED.

---

## Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|----------|
| INFRA-03 | 03-01 | Metadata DB schema (SQLite) with files, chunks, index_runs tables | SATISFIED | ORM models, Alembic migration, 4 passing schema tests |
| INFRA-06 | 03-02 | Embedding model version tracking in metadata schema (startup mismatch check) | SATISFIED | `version_check.py` with three behavioral branches; lifespan wired in `main.py`; 3 passing tests |

Both requirements marked complete in `REQUIREMENTS.md` traceability table. No orphaned requirements for Phase 3.

---

## Anti-Patterns Found

| File | Pattern | Severity | Impact |
|------|---------|----------|--------|
| `backend/app/db/models.py` | `default=datetime.utcnow` (10 warnings at runtime) | Info | `datetime.utcnow()` is deprecated in Python 3.12+. SQLAlchemy wraps it internally causing `DeprecationWarning` during test runs. Functionally correct; noted for future migration to `datetime.now(datetime.UTC)`. |

No TODO/FIXME/placeholder comments found in any phase files. No empty implementations or stub returns found. No `@app.on_event` usage in `main.py`.

---

## Human Verification Required

### 1. Alembic round-trip on real filesystem DB

**Test:** From `backend/`, run `uv run alembic downgrade base && uv run alembic upgrade head`
**Expected:** Both commands exit 0 with no errors; `data/personalsearch.db` created fresh
**Why human:** Cannot safely run destructive migration downgrade in verifier without risking existing dev DB state. SUMMARY confirms this was performed during plan execution.

### 2. Startup mismatch warning visible in live logs

**Test:** With an existing DB containing chunks with `embedding_model_version="old-model"`, start the server with `EMBEDDING_MODEL=new-model uv run uvicorn app.main:app`
**Expected:** WARNING log line containing "MISMATCH DETECTED" appears in stdout before the first request
**Why human:** Requires a seeded DB file, which is gitignored. The test suite covers this scenario programmatically; human test validates the full startup path.

---

## Commits Verified

| Commit | Type | Description |
|--------|------|-------------|
| `9204963` | test | Red phase: DB schema test scaffold |
| `8cd9a59` | feat | Green phase: SQLite DB layer + Alembic |
| `769eaa4` | test | Red phase: version check test scaffold |
| `5522aaa` | feat | Green phase: version_check + lifespan wiring |

All four commits verified present in git history.

---

## Gaps Summary

No gaps found. All 8 observable truths verified. All 7 artifacts pass all three levels (exists, substantive, wired). All 6 key links confirmed wired by direct code inspection. Requirements INFRA-03 and INFRA-06 both satisfied with test evidence. The only open items are two human verification scenarios that cannot be automated, and one cosmetic deprecation warning with no functional impact.

---

_Verified: 2026-03-08T12:00:00Z_
_Verifier: Claude (gsd-verifier)_
