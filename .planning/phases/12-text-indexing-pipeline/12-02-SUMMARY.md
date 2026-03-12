---
phase: 12-text-indexing-pipeline
plan: 02
subsystem: indexer
tags: [qdrant, fastembed, bm25, sparse-vectors, connector, tdd, deterministic-ids]

# Dependency graph
requires:
  - phase: 12-text-indexing-pipeline/12-01
    provides: Wave 0 skipped test stubs, conftest.py fixtures, fastembed + apscheduler installed
  - phase: 11-content-extraction-engine
    provides: ExtractionResult contract that indexer depends on
  - phase: 10-schema-auth-foundation
    provides: Source, File ORM models and StaticPool db_session fixture pattern
provides:
  - LocalSourceConnector: discovers files from Source record, stamps hostname on first run
  - EmbedPipeline: dense + BM25 sparse hybrid upsert to Qdrant with deterministic uuid5 point IDs
  - app/indexer/__init__.py: package exporting both classes
  - Fixed QdrantVectorDBProvider.upsert() using provided ids, not random uuid4
affects: [12-03-PLAN.md, 12-04-PLAN.md]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - Deterministic point IDs via uuid5(NAMESPACE_URL, f"{file_id}:{chunk_index}") — idempotent upserts
    - EmbedPipeline._ensure_collection() derives dense dimension from a test embed — handles non-default embedding models
    - Modifier.IDF set at collection creation — cannot be added retroactively; locked project decision

key-files:
  created:
    - backend/app/indexer/__init__.py
    - backend/app/indexer/connector.py
    - backend/app/indexer/embedding.py
  modified:
    - backend/app/providers/vector_db/qdrant.py (upsert() bug fix)
    - backend/tests/indexer/test_connector.py (stubs implemented + new test added)

key-decisions:
  - "uuid5(NAMESPACE_URL, file_id:chunk_index) for deterministic Qdrant point IDs — same file+chunk always maps to same UUID"
  - "EmbedPipeline payload must never contain raw text key (INDX-02) — enforced with assertion"
  - "QdrantVectorDBProvider.upsert() fixed to use provided ids parameter — uuid4 bug prevented idempotent indexing"

patterns-established:
  - "LocalSourceConnector: hostname stamped only when None — prevents overwriting user-configured hostnames"
  - "EmbedPipeline: collection creation derives dim from test embed — works with any EmbeddingProvider"

requirements-completed: [SRCS-01, SRCS-03, INDX-02]

# Metrics
duration: 2min
completed: 2026-03-12
---

# Phase 12 Plan 02: LocalSourceConnector + EmbedPipeline with deterministic Qdrant hybrid upsert

**LocalSourceConnector (SRCS-01/03), EmbedPipeline with BM25+dense Qdrant hybrid upsert, and QdrantVectorDBProvider uuid4 bug fix — all 3 connector tests green**

## Performance

- **Duration:** ~2 min
- **Started:** 2026-03-12T07:31:21Z
- **Completed:** 2026-03-12T07:33:08Z
- **Tasks:** 2 (TDD RED + GREEN)
- **Files modified:** 5

## Accomplishments

- Created LocalSourceConnector with hostname-stamping logic: stamps socket.gethostname() only when hostname is None
- Created EmbedPipeline with deterministic uuid5 point IDs, dense + BM25 sparse hybrid upsert, INDX-02 assertion
- Fixed QdrantVectorDBProvider.upsert() to use provided ids parameter instead of non-deterministic uuid4()
- All 3 connector tests pass (test_local_discover, test_hostname_stamped, test_hostname_not_overwritten)
- Full indexer test suite: 3 passed, 8 skipped (all wave 0 stubs intact)

## Task Commits

Each task was committed atomically:

1. **TDD RED: Add failing connector tests** - `91c97ca` (test)
2. **TDD GREEN: Implement LocalSourceConnector, EmbedPipeline, fix QdrantVectorDBProvider** - `962c000` (feat)

_Note: TDD tasks have two commits (test → feat)_

## Files Created/Modified

- `backend/app/indexer/__init__.py` - Package exports LocalSourceConnector and EmbedPipeline
- `backend/app/indexer/connector.py` - LocalSourceConnector: FileScanner-based file discovery, hostname stamping
- `backend/app/indexer/embedding.py` - EmbedPipeline: dense + BM25 sparse Qdrant upsert, deterministic uuid5 IDs
- `backend/app/providers/vector_db/qdrant.py` - Fixed upsert() to use provided ids[i] not uuid4()
- `backend/tests/indexer/test_connector.py` - Implemented 2 stubs + added test_hostname_not_overwritten

## Decisions Made

- uuid5(NAMESPACE_URL, f"{file_id}:{chunk_index}") for point IDs — same input always produces same UUID, enabling idempotent re-indexing
- EmbedPipeline asserts "text" not in payload at runtime (INDX-02) — makes the constraint explicit and testable
- QdrantVectorDBProvider fix uses enumerate-style indexing (range(len(ids))) — cleaner than zip and consistent with all three lists

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- app/indexer package is complete — 12-03-PLAN.md can now build IndexerService that wires LocalSourceConnector + EmbedPipeline
- QdrantVectorDBProvider is fixed — idempotent indexing will work correctly
- No blockers for subsequent plans

---
*Phase: 12-text-indexing-pipeline*
*Completed: 2026-03-12*
