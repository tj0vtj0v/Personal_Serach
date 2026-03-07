# Phase 3: Metadata Schema - Research

**Researched:** 2026-03-08
**Domain:** SQLite database schema, SQLAlchemy 2.0, Alembic migrations, FastAPI lifespan events
**Confidence:** HIGH

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| INFRA-03 | Metadata DB schema (SQLite) with files, chunks, index_runs tables | SQLAlchemy 2.0 ORM models + Alembic migrations + SQLite configuration |
| INFRA-06 | Embedding model version tracking in metadata schema (startup mismatch check) | `embedding_model_version` column on chunks table + FastAPI lifespan startup check |
</phase_requirements>

---

## Summary

Phase 3 introduces the SQLite metadata database that downstream phases (file crawling, search) depend on entirely. The database tracks three entities: indexed files (path, hash, mtime, size), text chunks (file FK, which embedding model produced the vector, and the Qdrant vector ID), and indexing runs (audit trail). A critical requirement is startup-time detection of embedding model version drift — if chunks were produced by a different embedding model than the one currently configured, the backend must log a clear warning so the operator knows a re-index is needed.

The stack is straightforward: **SQLAlchemy 2.0** for the ORM (sync mode — async adds complexity with no benefit at this phase since no concurrent load exists yet), **Alembic 1.18** for migrations with `render_as_batch=True` (mandatory for SQLite ALTER TABLE support), and the existing **FastAPI lifespan** context manager for startup logic. Because the project uses `uv` workspaces and all commands run via `uv run --directory backend`, dependency management is already settled.

SQLModel (the SQLAlchemy + Pydantic wrapper) is tempting but has documented autogenerate issues with Alembic and adds a layer of indirection. For a metadata-centric phase with no API request/response models involved, plain SQLAlchemy 2.0 + Pydantic (already in use) is the correct choice.

**Primary recommendation:** Use SQLAlchemy 2.0 (sync) + Alembic 1.18 with `render_as_batch=True`. Wire the startup mismatch check into the existing FastAPI lifespan context manager. Keep the DB file path configurable via environment variable.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| sqlalchemy | >=2.0.40 | ORM, schema definition, session management | De facto Python ORM; 2.0 API is stable and fully typed |
| alembic | >=1.18.0 | Schema versioning and migrations | Official SQLAlchemy migration tool; no alternative is standard |
| aiosqlite | — | **Not needed** (sync SQLAlchemy is correct here) | See note below |

**Sync vs async:** This phase defines schema and a startup check — no async I/O path exists yet. Using sync SQLAlchemy avoids the `aiosqlite` dependency and the additional complexity of async session management. When the file crawling pipeline (Phase 6) is added, if async is needed, the engine can be swapped then. Alembic's autogenerate also works more reliably with sync engines.

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pytest | >=9.0.2 (already installed) | Test the DB layer | Always — already in dev deps |
| pytest-asyncio | — | **Not needed** (sync tests suffice) | Only if async engine is introduced later |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| SQLAlchemy + Alembic | SQLModel + Alembic | SQLModel autogenerate has known bugs (creates tables on existing DBs); drops down to SQLAlchemy anyway when you need control |
| SQLAlchemy + Alembic | Tortoise ORM | Different async-only ORM, no benefit for SQLite metadata use case, not standard in the ecosystem |
| Alembic | manual `CREATE TABLE IF NOT EXISTS` | No version tracking, no rollback, violates INFRA-03 success criterion 4 |

**Installation:**
```bash
uv add --directory backend sqlalchemy>=2.0.40 alembic>=1.18.0
```

---

## Architecture Patterns

### Recommended Project Structure

```
backend/
├── app/
│   ├── db/
│   │   ├── __init__.py
│   │   ├── base.py          # DeclarativeBase, engine factory, get_session
│   │   ├── models.py        # File, Chunk, IndexRun ORM models
│   │   └── version_check.py # Embedding model mismatch check logic
│   ├── routers/
│   │   └── health.py        # existing
│   └── main.py              # lifespan hook wires DB init + mismatch check
├── alembic/
│   ├── env.py               # render_as_batch=True, imports Base.metadata
│   ├── script.py.mako
│   └── versions/
│       └── 0001_initial_schema.py
├── alembic.ini              # sqlalchemy.url points to DB file path
├── tests/
│   ├── db/
│   │   ├── test_models.py   # schema creation, FK constraints
│   │   └── test_version_check.py  # mismatch detection logic
│   └── test_health.py       # existing
└── pyproject.toml
```

### Pattern 1: Declarative ORM Models

**What:** Define all three tables as SQLAlchemy `DeclarativeBase` subclasses. The `embedding_model_version` column on `Chunk` satisfies INFRA-06.

**When to use:** Always — this is the standard SQLAlchemy 2.0 approach.

**Example:**
```python
# Source: SQLAlchemy 2.0 docs — https://docs.sqlalchemy.org/en/20/orm/declarative_tables.html
from datetime import datetime
from sqlalchemy import (
    String, Integer, Float, DateTime, ForeignKey, JSON, Text
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class File(Base):
    __tablename__ = "files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    path: Mapped[str] = mapped_column(Text, unique=True, nullable=False, index=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    mtime: Mapped[float] = mapped_column(Float, nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    chunks: Mapped[list["Chunk"]] = relationship(
        "Chunk", back_populates="file", cascade="all, delete-orphan"
    )


class Chunk(Base):
    __tablename__ = "chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    file_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("files.id", ondelete="CASCADE"), nullable=False, index=True
    )
    embedding_model_version: Mapped[str] = mapped_column(
        String(255), nullable=False, index=True
    )
    vector_id: Mapped[str] = mapped_column(String(255), nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    file: Mapped["File"] = relationship("File", back_populates="chunks")


class IndexRun(Base):
    __tablename__ = "index_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="running")
    stats: Mapped[dict | None] = mapped_column(JSON, nullable=True)
```

### Pattern 2: Engine and Session Factory

**What:** Centralized engine creation with a configurable DB path from environment variable. Session provided as a generator for dependency injection.

**When to use:** Always — centralizes the DB URL in one place.

**Example:**
```python
# backend/app/db/base.py
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from typing import Generator

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/personalsearch.db")

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},  # Required for SQLite with threads
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_session() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session
```

**Key detail:** `check_same_thread=False` is mandatory for SQLite when FastAPI handles multiple requests across threads. SQLAlchemy's session management makes this safe.

### Pattern 3: FastAPI Lifespan Hook for DB Init and Mismatch Check

**What:** The modern FastAPI lifespan context manager (replaces deprecated `@app.on_event("startup")`). Runs schema creation and the embedding model mismatch check on startup.

**When to use:** Always — `@app.on_event` was deprecated in FastAPI 0.95.0.

**Example:**
```python
# backend/app/main.py
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.db.base import engine
from app.db.models import Base
from app.db.version_check import check_embedding_model_version

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create tables if they don't exist (Alembic handles migrations;
    # this is a safety net for the first run before alembic upgrade is called)
    Base.metadata.create_all(bind=engine)
    check_embedding_model_version()
    yield
    # Shutdown: nothing to clean up for SQLite


app = FastAPI(title="PersonalSearch API", version="0.1.0", lifespan=lifespan)
```

**Important note on create_all vs Alembic:** `Base.metadata.create_all` is acceptable for initial table creation but does NOT run migrations. The correct production workflow is: run `alembic upgrade head` before starting the server. The lifespan `create_all` call acts as a safety net for development and the very first startup. Document this distinction clearly in the plan.

### Pattern 4: Embedding Model Version Mismatch Check

**What:** On startup, query the distinct set of `embedding_model_version` values from the chunks table. Compare against `EMBEDDING_MODEL` from environment. Log a warning if they differ.

**When to use:** Every startup — INFRA-06 requirement.

**Example:**
```python
# backend/app/db/version_check.py
import logging
import os
from sqlalchemy import select, distinct
from sqlalchemy.orm import Session
from app.db.base import SessionLocal
from app.db.models import Chunk

logger = logging.getLogger(__name__)

CURRENT_EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")


def check_embedding_model_version() -> None:
    """
    Compare the current embedding model version against versions stored in the
    chunks table. Logs a WARNING if a mismatch is detected — this indicates
    that stored embeddings were produced by a different model and a re-index
    may be needed.
    """
    with SessionLocal() as session:
        stored_versions: list[str] = session.execute(
            select(distinct(Chunk.embedding_model_version))
        ).scalars().all()

    if not stored_versions:
        logger.info(
            "No chunks found in database. Embedding model version check skipped."
        )
        return

    mismatched = [v for v in stored_versions if v != CURRENT_EMBEDDING_MODEL]
    if mismatched:
        logger.warning(
            "EMBEDDING MODEL MISMATCH DETECTED: "
            "Current model=%r but chunks exist from model(s)=%r. "
            "Stored embeddings are incompatible. Re-index required.",
            CURRENT_EMBEDDING_MODEL,
            mismatched,
        )
    else:
        logger.info(
            "Embedding model version check passed. All chunks use model=%r.",
            CURRENT_EMBEDDING_MODEL,
        )
```

### Pattern 5: Alembic env.py for SQLite

**What:** Alembic env.py configured with `render_as_batch=True` (mandatory for SQLite ALTER TABLE support), importing `Base.metadata` for autogenerate.

**When to use:** Always when using SQLite with Alembic — without this, Alembic cannot ALTER existing tables (SQLite limitation).

**Key configuration (alembic/env.py):**
```python
# Source: https://alembic.sqlalchemy.org/en/latest/batch.html
from app.db.base import DATABASE_URL
from app.db.models import Base  # noqa: F401 — required for autogenerate

config.set_main_option("sqlalchemy.url", DATABASE_URL)
target_metadata = Base.metadata

def run_migrations_online():
    connectable = engine_from_config(
        config.get_section(config.config_ini_section),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,  # REQUIRED for SQLite
        )
        with context.begin_transaction():
            context.run_migrations()
```

**alembic.ini SQLite URL:**
```ini
sqlalchemy.url = sqlite:///./data/personalsearch.db
```

### Anti-Patterns to Avoid

- **`@app.on_event("startup")`:** Deprecated since FastAPI 0.95.0. Use `lifespan` context manager.
- **Async engine for this phase:** Adds `aiosqlite` dependency and async session complexity with no benefit — the metadata DB at this phase has no concurrent async workload.
- **SQLModel for schema-only work:** SQLModel's Alembic autogenerate generates CREATE TABLE statements for existing tables; use plain SQLAlchemy 2.0 ORM instead.
- **Skipping `check_same_thread=False`:** SQLite raises `ProgrammingError: SQLite objects created in a thread can only be used in that same thread` without this flag.
- **Hardcoding DB file path:** Use `DATABASE_URL` environment variable so Docker volume mounts work correctly (consistent with Phase 2 patterns of `.env` + Docker).

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Schema versioning | Custom version table + manual DDL | Alembic | Alembic handles forward/backward migrations, autogenerate, batch SQLite operations, and has 15 years of production hardening |
| Concurrent SQLite access | Custom locking code | `check_same_thread=False` + WAL mode pragma | SQLite WAL handles reader/writer concurrency correctly; custom locking is error-prone |
| ORM session lifecycle | Custom context managers | `sessionmaker` + generator `get_session` | SQLAlchemy's session factory handles cleanup, rollback on exception, and connection pooling |
| Model-to-dict serialization | Manual `__dict__` access | Pydantic models (already in stack) | Consistent with existing FastAPI patterns; handles nested objects correctly |

**Key insight:** The migration problem in SQLite is non-trivial (ALTER TABLE requires copy-drop-recreate). Alembic with `render_as_batch=True` handles this transparently — any attempt to replicate it manually will have edge cases around constraints and indexes.

---

## Common Pitfalls

### Pitfall 1: SQLite ALTER TABLE Failures Without Batch Mode

**What goes wrong:** Running `alembic upgrade head` on a migration that adds a column to an existing table raises `OperationalError: near "ALTER": syntax error` because SQLite does not support `ALTER TABLE ADD COLUMN` with constraints.

**Why it happens:** SQLite's ALTER TABLE is extremely limited — it only supports renaming tables and adding columns without constraints. Alembic's default migration style uses ALTER TABLE statements that work on PostgreSQL/MySQL but not SQLite.

**How to avoid:** Set `render_as_batch=True` in both `run_migrations_offline()` and `run_migrations_online()` in `alembic/env.py`. This causes Alembic to use the copy-rename pattern instead.

**Warning signs:** Works fine with `create_all()` on a fresh DB but fails when running migrations against an existing DB.

### Pitfall 2: DB File Path Mismatch Between Alembic and Runtime

**What goes wrong:** Alembic runs migrations against `./personalsearch.db` (relative to where `alembic` CLI is invoked) while FastAPI connects to a different path at runtime, leaving the app without the migrated schema.

**Why it happens:** Alembic resolves relative paths from the current working directory, which differs between `alembic upgrade head` (run from repo root) and `uvicorn` startup.

**How to avoid:** Use an absolute path or a single `DATABASE_URL` environment variable imported in both `alembic/env.py` and `app/db/base.py`. In Docker, set `DATABASE_URL=sqlite:////data/personalsearch.db` (note four slashes for absolute path). Ensure the `/data` volume is mounted consistently.

**Warning signs:** `OperationalError: no such table: files` at runtime despite migrations appearing to succeed.

### Pitfall 3: `create_all` Silently Skipping Schema Changes

**What goes wrong:** Developer modifies a model (adds column), runs the app, and `create_all` does not apply the change because the table already exists. The change is silently ignored.

**Why it happens:** `Base.metadata.create_all()` only creates tables that do not exist — it never alters existing tables.

**How to avoid:** Treat `create_all` as first-run bootstrapping only. For any schema change, always generate and run an Alembic migration. Document in the codebase that `alembic upgrade head` must be run before starting the server after schema changes.

**Warning signs:** New columns not appearing in the database after code changes.

### Pitfall 4: Mismatch Check Failing Silently on Empty DB

**What goes wrong:** On a fresh installation with no indexed chunks, the mismatch check queries `Chunk.embedding_model_version` and gets an empty result set. Without an explicit empty-set guard, the code may log a false mismatch or raise an exception.

**Why it happens:** `SELECT DISTINCT embedding_model_version FROM chunks` returns zero rows on a new database. Naive comparison logic may misinterpret this.

**How to avoid:** Guard the check: if `stored_versions` is empty, log at INFO level ("no chunks yet, skipping check") and return early without warning.

**Warning signs:** WARNING log on every first startup of a fresh installation.

### Pitfall 5: Alembic Cannot Find Models for Autogenerate

**What goes wrong:** `alembic revision --autogenerate` generates an empty migration (no `op.create_table` calls) because it cannot find the ORM model definitions.

**Why it happens:** `target_metadata` in `env.py` is set but the model modules are never imported, so `Base.metadata` has no tables registered.

**How to avoid:** Import all model modules in `alembic/env.py` before referencing `Base.metadata`:
```python
from app.db import models  # noqa: F401 — registers all models with Base.metadata
```

**Warning signs:** Autogenerate produces `def upgrade(): pass` — a migration with no operations.

---

## Code Examples

Verified patterns from official sources:

### SQLite WAL Mode Pragma (Connection Event)

```python
# Source: SQLAlchemy docs — https://docs.sqlalchemy.org/en/20/dialects/sqlite.html
from sqlalchemy import event

@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()
```

WAL mode improves read concurrency (readers don't block writers). `foreign_keys=ON` is disabled by default in SQLite and must be explicitly enabled per connection.

### pytest Fixture for In-Memory SQLite DB

```python
# Standard pattern for testing SQLAlchemy models
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db.models import Base

TEST_DATABASE_URL = "sqlite:///:memory:"

@pytest.fixture(scope="function")
def db_engine():
    engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()

@pytest.fixture(scope="function")
def db_session(db_engine):
    Session = sessionmaker(bind=db_engine)
    session = Session()
    yield session
    session.close()
```

### Alembic Initial Migration Structure

```python
# alembic/versions/0001_initial_schema.py
"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-03-08

"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "files",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("path", sa.Text(), unique=True, nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("mtime", sa.Float(), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_files_path", "files", ["path"])

    op.create_table(
        "chunks",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("file_id", sa.Integer(), sa.ForeignKey("files.id", ondelete="CASCADE"), nullable=False),
        sa.Column("embedding_model_version", sa.String(255), nullable=False),
        sa.Column("vector_id", sa.String(255), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_chunks_file_id", "chunks", ["file_id"])
    op.create_index("ix_chunks_embedding_model_version", "chunks", ["embedding_model_version"])

    op.create_table(
        "index_runs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("status", sa.String(50), nullable=False, default="running"),
        sa.Column("stats", sa.JSON(), nullable=True),
    )


def downgrade():
    op.drop_table("index_runs")
    op.drop_table("chunks")
    op.drop_table("files")
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `@app.on_event("startup")` | `lifespan` context manager | FastAPI 0.95.0 (2023) | Startup/shutdown in one function; cleaner resource management |
| SQLAlchemy 1.x `Column()` style | SQLAlchemy 2.0 `Mapped[]` + `mapped_column()` | SQLAlchemy 2.0 (2023) | Full type annotation support; IDE autocompletion; mypy-compatible |
| `Session` as global | Dependency-injected `get_session()` generator | SQLAlchemy 2.x best practice | Request-scoped sessions; proper cleanup on exception |
| Manual schema versioning | Alembic | Alembic has been standard since ~2013 | Rollback support, autogenerate, batch mode for SQLite |

**Deprecated/outdated:**
- `@app.on_event("startup")`: Deprecated FastAPI 0.95.0. Use `lifespan`.
- SQLAlchemy 1.x `Column(String, ...)` syntax: Still works but `Mapped[str]` + `mapped_column()` is now standard in 2.0.
- `create_engine` with `echo=True` in production: Dev-only debug flag; produces excessive logs.

---

## Open Questions

1. **DB file location in Docker volume**
   - What we know: Phase 2 defined `DATA_MOUNT` env var defaulting to `/mnt` for the data volume. The SQLite file should live on this mount so it persists across container restarts.
   - What's unclear: Whether to use `DATA_MOUNT/personalsearch.db` or a dedicated subdirectory.
   - Recommendation: Default `DATABASE_URL=sqlite:///$(DATA_MOUNT)/personalsearch.db` or `sqlite:////data/personalsearch.db` with a named volume. Planner should decide the exact path convention and document it in the plan.

2. **`EMBEDDING_MODEL` environment variable naming**
   - What we know: The mismatch check needs to compare current vs stored model name. Phase 5 (Hardware Profiles) will define model selection logic.
   - What's unclear: The canonical env var name for the embedding model hasn't been established yet.
   - Recommendation: Define `EMBEDDING_MODEL` in this phase as a stub default (`"nomic-embed-text"`); Phase 5 will override it with hardware-adaptive logic.

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 9.0.2 (already installed in dev deps) |
| Config file | `backend/pyproject.toml` — `[tool.pytest.ini_options]` with `testpaths = ["tests"]` |
| Quick run command | `uv run --directory backend pytest tests/db/ -x -q` |
| Full suite command | `uv run --directory backend pytest -x -q` |

### Phase Requirements to Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| INFRA-03 | `files` table created with correct columns | unit | `uv run --directory backend pytest tests/db/test_models.py::test_files_table_schema -x` | Wave 0 |
| INFRA-03 | `chunks` table created with FK to files | unit | `uv run --directory backend pytest tests/db/test_models.py::test_chunks_table_schema -x` | Wave 0 |
| INFRA-03 | `index_runs` table created with JSON stats column | unit | `uv run --directory backend pytest tests/db/test_models.py::test_index_runs_table_schema -x` | Wave 0 |
| INFRA-03 | Deleting a file cascades to delete its chunks | unit | `uv run --directory backend pytest tests/db/test_models.py::test_cascade_delete -x` | Wave 0 |
| INFRA-06 | Mismatch check logs WARNING when stored model != current model | unit | `uv run --directory backend pytest tests/db/test_version_check.py::test_mismatch_warning -x` | Wave 0 |
| INFRA-06 | Mismatch check logs INFO (no warning) when models match | unit | `uv run --directory backend pytest tests/db/test_version_check.py::test_no_mismatch -x` | Wave 0 |
| INFRA-06 | Mismatch check skips gracefully on empty chunks table | unit | `uv run --directory backend pytest tests/db/test_version_check.py::test_empty_db -x` | Wave 0 |

### Sampling Rate

- **Per task commit:** `uv run --directory backend pytest tests/db/ -x -q`
- **Per wave merge:** `uv run --directory backend pytest -x -q`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `backend/tests/db/__init__.py` — package marker
- [ ] `backend/tests/db/test_models.py` — covers INFRA-03 schema and cascade delete
- [ ] `backend/tests/db/test_version_check.py` — covers INFRA-06 mismatch check logic
- [ ] `backend/tests/db/conftest.py` — shared `db_engine` and `db_session` fixtures (in-memory SQLite)

---

## Sources

### Primary (HIGH confidence)

- [SQLAlchemy 2.0 ORM Declarative Docs](https://docs.sqlalchemy.org/en/20/orm/declarative_tables.html) — `Mapped[]`, `mapped_column()` syntax, relationship patterns
- [Alembic 1.18.4 Batch Migrations](https://alembic.sqlalchemy.org/en/latest/batch.html) — `render_as_batch=True`, SQLite constraint handling
- [FastAPI Lifespan Events](https://fastapi.tiangolo.com/advanced/events/) — lifespan context manager, deprecation of `@app.on_event`
- [FastAPI SQL Databases Tutorial](https://fastapi.tiangolo.com/tutorial/sql-databases/) — session management, dependency injection pattern

### Secondary (MEDIUM confidence)

- SQLAlchemy 2.0.48 released 2026-03-02 (verified via sqlalchemy.org blog) — version confirmed current
- Alembic 1.18.4 confirmed current version (verified via pypi.org)
- aiosqlite 0.22.1 current — not needed for this phase (sync engine recommended)
- pytest-asyncio 1.3.0 current — not needed for this phase (sync tests)

### Tertiary (LOW confidence)

- WAL mode + `foreign_keys=ON` via SQLAlchemy event listener — pattern seen across multiple blog posts; not verified against official SQLAlchemy docs directly but consistent with SQLite documentation behavior

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — SQLAlchemy 2.0 and Alembic are the definitive standard; versions verified against official sources
- Architecture: HIGH — Patterns verified against FastAPI official docs and Alembic official docs
- Pitfalls: HIGH — SQLite/Alembic batch mode requirement is documented in official Alembic docs; thread-safety flag is documented in SQLAlchemy SQLite dialect docs
- Version check pattern: MEDIUM — Custom implementation; pattern is straightforward Python but the specific env var name (`EMBEDDING_MODEL`) is a project decision not yet formalized

**Research date:** 2026-03-08
**Valid until:** 2026-06-08 (stable ecosystem — SQLAlchemy and Alembic change slowly)
