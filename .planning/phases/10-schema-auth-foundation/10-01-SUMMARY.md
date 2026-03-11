---
phase: 10-schema-auth-foundation
plan: 01
subsystem: database
tags: [sqlalchemy, alembic, sqlite, orm, migration, multi-user, rbac]

# Dependency graph
requires:
  - phase: 01-project-scaffolding
    provides: Initial SQLAlchemy Base, Alembic setup with 0001 migration, test fixture infrastructure
provides:
  - Alembic migration 0002 creating users, groups, user_groups, sources, source_grants tables with cascade FKs
  - source_id FK column added to files table via batch_alter_table
  - User, Group, UserGroup, Source, SourceGrant ORM models in SQLAlchemy 2.0 Mapped style
  - File model extended with source_id and source relationship
  - Wave 0 test stubs for admin router (10 tests, FOUND-03/04/05) and permissions (4 tests, USER-01)
affects:
  - 10-02-PLAN (auth upgrade uses User model)
  - 10-03-PLAN (admin router implements test stubs)
  - 10-04-PLAN (permissions implements test stubs)
  - All v2.0 phases touching users or sources

# Tech tracking
tech-stack:
  added: []
  patterns:
    - SQLAlchemy 2.0 Mapped/mapped_column style for all new models
    - Alembic batch_alter_table for SQLite-compatible ALTER TABLE
    - Wave 0 stub pattern: skip-marked test stubs created ahead of implementation plans

key-files:
  created:
    - backend/alembic/versions/0002_schema_auth_foundation.py
    - backend/tests/admin/__init__.py
    - backend/tests/admin/test_admin_router.py
    - backend/tests/auth/test_permissions.py
  modified:
    - backend/app/db/models.py
    - backend/tests/db/test_models.py

key-decisions:
  - "All new ORM models kept in single models.py file — required for Base.metadata.create_all to find them in test fixtures"
  - "SQLite batch_alter_table used for files.source_id addition — ALTER TABLE not natively supported in SQLite"
  - "Wave 0 test stubs use pytest.mark.skip rather than xfail — stubs have no body yet, skip is more appropriate"
  - "SourceGrant user_id and group_id are both nullable — a grant can apply to a user, a group, or both"

patterns-established:
  - "Migration pattern: each Alembic revision file has down_revision pointing to previous revision string"
  - "Cascade pattern: UserGroup FK to users uses ondelete=CASCADE so deleting a user removes group memberships"
  - "Stub pattern: Wave 0 stubs carry JIRA-style requirement references (FOUND-03) in docstrings and skip reason"

requirements-completed: [FOUND-01]

# Metrics
duration: 15min
completed: 2026-03-11
---

# Phase 10 Plan 01: Schema Auth Foundation Summary

**Alembic migration 0002 adding users/groups/sources multi-user schema, SQLAlchemy 2.0 ORM models with cascade relationships, and Wave 0 test stubs for all subsequent Phase 10 plans**

## Performance

- **Duration:** ~15 min
- **Started:** 2026-03-11T00:00:00Z
- **Completed:** 2026-03-11T00:15:00Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments

- Alembic migration 0002 creates users, groups, user_groups, sources, source_grants tables with correct cascade FKs and indexes; adds source_id FK column to files via SQLite-compatible batch_alter_table
- User, Group, UserGroup, Source, SourceGrant ORM models added to models.py using SQLAlchemy 2.0 Mapped style with full cascade relationships
- Wave 0 test stubs created (10 for admin router, 4 for permissions) — all collected by pytest as SKIPPED with no errors; full suite 56 passed, 14 skipped, 0 failed

## Task Commits

Each task was committed atomically:

1. **Task 1: Alembic migration 0002 and extended ORM models** - `9a98ea8` (feat)
2. **Task 2: Wave 0 test stubs for admin router and permissions** - `039f6a9` (feat)

**Plan metadata:** (docs commit — see final commit below)

## Files Created/Modified

- `backend/alembic/versions/0002_schema_auth_foundation.py` - Alembic migration 0002 with 5 new tables and files.source_id column
- `backend/app/db/models.py` - Extended with User, Group, UserGroup, Source, SourceGrant classes; File model updated with source_id and source relationship
- `backend/tests/db/test_models.py` - Extended with 8 new schema assertion tests (all green)
- `backend/tests/admin/__init__.py` - Empty package init for admin test directory
- `backend/tests/admin/test_admin_router.py` - 10 skip-stubbed tests for FOUND-03, FOUND-04, FOUND-05
- `backend/tests/auth/test_permissions.py` - 4 skip-stubbed tests for USER-01

## Decisions Made

- All new ORM models kept in single models.py file — required for Base.metadata.create_all to find all tables in in-memory test fixtures
- SQLite batch_alter_table used for adding files.source_id — SQLite does not support native ALTER TABLE ADD COLUMN with FK
- Wave 0 stubs use pytest.mark.skip (not xfail) since stubs have empty bodies and no assertion logic yet
- SourceGrant.user_id and group_id are both nullable — a grant can target a user, a group, or conceptually both

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Migration 0002 and ORM models are ready — Plan 10-02 (auth upgrade) can import User model and build Argon2id hashing
- Wave 0 stub files exist as targets for Plans 10-03 and 10-04
- Base.metadata includes all new tables, so test fixtures pick them up automatically via create_all

---
*Phase: 10-schema-auth-foundation*
*Completed: 2026-03-11*
