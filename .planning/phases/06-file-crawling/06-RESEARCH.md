# Phase 6: File Crawling - Research

**Researched:** 2026-03-08
**Domain:** Filesystem traversal, content hashing, incremental change detection, SQLAlchemy upsert
**Confidence:** HIGH

## Summary

Phase 6 builds the file discovery engine that populates the metadata DB. The crawler recursively walks configured paths, computes a content hash + mtime for each file, compares against the existing DB to classify files as new/modified/unchanged/deleted, and records a summary `index_runs` row. No text extraction or embedding happens here — this phase only produces a clean, accurate `files` table.

The DB schema (Phase 3) already defines exactly what the crawler writes: `files.path`, `files.content_hash`, `files.mtime`, `files.size`, `index_runs.stats`. The cascade-delete FK from `chunks` to `files` means deleting a `File` row automatically removes its chunks — no manual chunk cleanup needed. The project is Python >=3.12, so `pathlib.Path.walk()` (added in 3.12) is available and preferred over `os.walk()` for its Path-object return type, and `hashlib.file_digest()` (added in 3.11) is available for clean streaming hashing.

Configuration (which paths to crawl, which patterns to exclude) will live in a `crawl_config.json` file loaded at startup — consistent with how hardware detection reads `HARDWARE_PROFILE` from env — with env-var override for the config file path. No new PyPI dependencies are needed: all required tools are in the stdlib or already installed (`pathlib`, `hashlib`, `sqlalchemy`).

**Primary recommendation:** Implement a `CrawlConfig` dataclass (loaded from JSON), a `FileScanner` that uses `Path.walk()` with in-place `dirs` pruning for exclusions, `hashlib.file_digest()` for content hashing, and a `CrawlService` that orchestrates classification + SQLAlchemy upsert. Use `insert().on_conflict_do_update()` from `sqlalchemy.dialects.sqlite` for atomic upserts on `path`.

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| CRAWL-01 | File discovery across configured drives/paths with recursive traversal | `Path.walk()` (Python 3.12) with configurable root paths loaded from `crawl_config.json`; multi-root support via loop over configured paths |
| CRAWL-02 | Smart file exclusion patterns (.git, IDE configs, __pycache__, node_modules, build artifacts) | In-place `dirs` pruning in `Path.walk()` loop using fnmatch; no external library needed for fixed pattern list |
| CRAWL-03 | Incremental change detection via content hash + mtime comparison | Fast path: compare `st_mtime` first; hash only on mtime change or missing record; SQLAlchemy upsert on conflict |
| CRAWL-04 | Deleted file cleanup — remove chunks for files no longer present on disk | Collect all scanned paths as a set; query DB paths; set-difference gives deletions; cascade-delete removes chunks automatically |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| pathlib (stdlib) | Python 3.12 | `Path.walk()` recursive traversal | Built-in, Path objects, cleaner than `os.walk` in 3.12+ |
| hashlib (stdlib) | Python 3.11 | `file_digest()` streaming SHA-256 | Stdlib, streams chunks without loading file into memory |
| fnmatch (stdlib) | Any | Pattern matching for exclusions | Stdlib, no dependency; sufficient for fixed exclusion set |
| sqlalchemy | 2.0.x (already installed) | Upsert + delete operations on files table | Already in pyproject.toml; `insert().on_conflict_do_update()` |
| json (stdlib) | Any | Load crawl_config.json | Simple enough for config; no need for TOML/YAML |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pathspec | 1.0.4 | Gitignore-style pattern matching | Only if user-defined exclusion patterns need full gitignore syntax (negation, `**`). Not needed for the fixed exclusion set in CRAWL-02. |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `Path.walk()` | `os.walk()` | `os.walk` yields strings, requires `os.path.join`; `Path.walk()` yields Path objects directly — prefer `Path.walk()` on Python 3.12 |
| `hashlib.file_digest()` | Manual chunked read | Manual is fine but more boilerplate; `file_digest()` is the stdlib-recommended approach since 3.11 |
| fnmatch in-place pruning | `pathspec` library | `pathspec` adds a dependency and full gitignore semantics we don't need yet; fnmatch is sufficient |
| `crawl_config.json` | env-var list | JSON allows structured config (paths + exclusions + per-path options); env-var list is fragile for multi-path configs |

**Installation:** No new packages needed. All tools are stdlib or already in `pyproject.toml`.

## Architecture Patterns

### Recommended Project Structure
```
backend/app/
├── crawl/
│   ├── __init__.py
│   ├── config.py        # CrawlConfig dataclass + JSON loader
│   ├── scanner.py       # FileScanner — walk + hash + exclude
│   └── service.py       # CrawlService — DB upsert, delete, index_runs
backend/tests/crawl/
│   ├── __init__.py
│   ├── conftest.py      # tmp_path fixtures, in-memory DB session
│   ├── test_config.py   # CrawlConfig load/validate
│   ├── test_scanner.py  # FileScanner with tmp_path trees
│   └── test_service.py  # CrawlService — upsert, delete, stats
data/
└── crawl_config.json    # Runtime config (gitignored, user-editable)
```

### Pattern 1: Config Loading with Env Override
**What:** Load `crawl_config.json` from a path, defaulting to `./data/crawl_config.json`, with `CRAWL_CONFIG_PATH` env-var override. Mirrors `DATABASE_URL` pattern already established.
**When to use:** Always — config must be externalizable for Docker volume mounts.
**Example:**
```python
# Source: established project pattern (hardware.py / base.py)
import json, os
from dataclasses import dataclass, field

DEFAULT_EXCLUSIONS = [
    ".git", "__pycache__", "node_modules", ".venv", "venv",
    ".idea", ".vscode", "*.egg-info", "dist", "build",
    ".mypy_cache", ".pytest_cache", ".tox", ".DS_Store",
]

@dataclass
class CrawlConfig:
    paths: list[str]
    exclusions: list[str] = field(default_factory=lambda: list(DEFAULT_EXCLUSIONS))

def load_crawl_config() -> CrawlConfig:
    config_path = os.getenv("CRAWL_CONFIG_PATH", "./data/crawl_config.json")
    with open(config_path) as f:
        data = json.load(f)
    return CrawlConfig(
        paths=data["paths"],
        exclusions=data.get("exclusions", DEFAULT_EXCLUSIONS),
    )
```

### Pattern 2: FileScanner with In-Place Dir Pruning
**What:** Use `Path.walk()` with `top_down=True` (default) and modify `dirs` list in-place to skip excluded directories. This prevents descending into excluded subtrees entirely.
**When to use:** Core traversal — always.
**Example:**
```python
# Source: https://docs.python.org/3/library/pathlib.html#pathlib.Path.walk
import fnmatch
from pathlib import Path

def scan_path(root: Path, exclusions: list[str]) -> list[Path]:
    found = []
    for dirpath, dirs, files in root.walk(on_error=_log_error):
        # Prune excluded directories IN-PLACE — prevents descent
        dirs[:] = [
            d for d in dirs
            if not any(fnmatch.fnmatch(d, pat) for pat in exclusions)
        ]
        for filename in files:
            # Also skip files matching exclusion patterns
            if not any(fnmatch.fnmatch(filename, pat) for pat in exclusions):
                found.append(dirpath / filename)
    return found

def _log_error(err: OSError) -> None:
    import logging
    logging.getLogger(__name__).warning("Scan error: %s", err)
```

### Pattern 3: Fast Incremental Change Detection
**What:** Two-phase check — compare `mtime` first (cheap stat), only compute content hash when mtime changed or file is new. This avoids hashing every file on every crawl.
**When to use:** Always in the crawl loop.
**Example:**
```python
# Source: Python docs hashlib.file_digest (Python 3.11+)
import hashlib
from pathlib import Path

def compute_hash(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def classify_file(path: Path, db_record: "File | None") -> str:
    """Returns 'new', 'modified', or 'unchanged'."""
    stat = path.stat()
    if db_record is None:
        return "new"
    if stat.st_mtime == db_record.mtime:
        return "unchanged"   # Fast path — skip hash
    # mtime changed: verify with hash
    current_hash = compute_hash(path)
    if current_hash == db_record.content_hash:
        return "unchanged"   # mtime clock drift; content identical
    return "modified"
```

### Pattern 4: SQLite Upsert via SQLAlchemy
**What:** Use `sqlalchemy.dialects.sqlite.insert` with `on_conflict_do_update()` targeting the `path` unique constraint. Atomic: no separate select-then-insert logic.
**When to use:** For both new files and modified files (upsert handles both).
**Example:**
```python
# Source: https://docs.sqlalchemy.org/en/20/dialects/sqlite.html#insert-on-conflict-upsert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from app.db.models import File

def upsert_file(session, path: str, content_hash: str, mtime: float, size: int):
    stmt = sqlite_insert(File).values(
        path=path,
        content_hash=content_hash,
        mtime=mtime,
        size=size,
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=["path"],
        set_={
            "content_hash": stmt.excluded.content_hash,
            "mtime": stmt.excluded.mtime,
            "size": stmt.excluded.size,
            "updated_at": stmt.excluded.updated_at,
        },
    )
    session.execute(stmt)
```

### Pattern 5: Deleted File Detection via Set Difference
**What:** After scanning, compare the set of scanned paths against DB paths. Delete `File` rows for paths no longer on disk — cascade deletes chunks automatically.
**When to use:** Always at end of crawl, before committing index_run stats.
**Example:**
```python
from app.db.models import File

def delete_missing_files(session, scanned_paths: set[str]) -> int:
    db_paths = {row.path for row in session.query(File.path).all()}
    deleted_paths = db_paths - scanned_paths
    if not deleted_paths:
        return 0
    session.query(File).filter(File.path.in_(deleted_paths)).delete(
        synchronize_session="fetch"
    )
    return len(deleted_paths)
# Cascade delete (chunks.file_id FK ondelete=CASCADE) removes chunks automatically
# when File rows are deleted — confirmed in models.py and 0001 migration.
```

### Pattern 6: IndexRun Record
**What:** Create an `IndexRun` at crawl start with `status="running"`, update to `status="completed"` (or `"failed"`) at end with stats dict.
**Example:**
```python
from datetime import datetime
from app.db.models import IndexRun

def start_run(session) -> IndexRun:
    run = IndexRun(started_at=datetime.utcnow(), status="running")
    session.add(run)
    session.commit()
    return run

def finish_run(session, run: IndexRun, stats: dict, failed: bool = False):
    run.finished_at = datetime.utcnow()
    run.status = "failed" if failed else "completed"
    run.stats = stats  # {"new": N, "modified": N, "deleted": N, "unchanged": N, "errors": N}
    session.commit()
```

### Anti-Patterns to Avoid
- **Modifying `dirs` by reassignment** (`dirs = [...]`): Only in-place modification (`dirs[:] = [...]`) prunes the walk; reassignment is a local rebind and has no effect on `Path.walk()`.
- **Hashing every file on every crawl**: Always check `mtime` first. Hashing is I/O-intensive and defeats the purpose of incremental crawling.
- **Loading entire file into memory for hashing**: Use `hashlib.file_digest()` or chunked read — never `hashlib.sha256(path.read_bytes()).hexdigest()` on large files.
- **Following symlinks without tracking visited inodes**: `follow_symlinks=False` (the `Path.walk` default) is correct. Following symlinks can cause infinite loops.
- **Bulk-loading all DB paths into Python dicts at scale**: For tens of millions of files, prefer a DB-side set operation. At personal-use scale (< 1M files), loading all paths is fine.
- **Deleting File rows with `synchronize_session=False`**: Use `"fetch"` to keep the session in sync, or flush + expire before further queries.
- **Catching bare `Exception` in scan loop without logging**: Always use `on_error=` callback in `Path.walk()` to log permission errors without aborting the entire crawl.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Streaming file hash | Manual chunk loop with `update()` | `hashlib.file_digest()` | Stdlib-correct, handles binary mode, avoids memory load |
| Gitignore-style pattern matching | Custom regex exclusion engine | `pathspec` (if needed) | Handles edge cases: negation, `**`, trailing `/` for dirs |
| Upsert logic | SELECT-then-INSERT-or-UPDATE | `insert().on_conflict_do_update()` | Atomic, race-condition-free, single SQL statement |
| Cascade chunk delete | Manual `DELETE FROM chunks WHERE file_id IN (...)` | SQLAlchemy cascade via `File` delete | Already defined in schema (`ondelete="CASCADE"`) |

**Key insight:** The SQLite `ondelete="CASCADE"` on `chunks.file_id` means deleting `File` rows is the only cleanup needed — chunks vanish automatically. This was established and tested in Phase 3.

## Common Pitfalls

### Pitfall 1: In-Place Dir Pruning
**What goes wrong:** Exclusion patterns don't work — excluded dirs are still traversed.
**Why it happens:** `dirs = [filtered]` rebinds the local variable; `Path.walk()` already captured the original list reference.
**How to avoid:** Always use `dirs[:] = [filtered]` (slice assignment mutates the list in place).
**Warning signs:** Crawl takes much longer than expected; `node_modules` or `.git` paths appear in the DB.

### Pitfall 2: mtime Precision on Windows
**What goes wrong:** Files appear "modified" on every crawl despite no content change.
**Why it happens:** Windows NTFS mtime has 100ns precision; Python `st_mtime` returns a float, which can have floating-point representation drift when stored and retrieved from SQLite `FLOAT`.
**How to avoid:** Store mtime as-is (existing schema uses `Float`). If spurious re-hashes are seen, compare with a small epsilon (`abs(stat.st_mtime - db_mtime) < 1e-6`) or use integer microseconds. For v1, trust the hash comparison as the final arbiter — mtime is only a fast-skip optimization.

### Pitfall 3: Permission Errors Aborting the Crawl
**What goes wrong:** Crawl crashes on `PermissionError` for a system directory.
**Why it happens:** `Path.walk()` calls `os.scandir()` internally; on error it calls `on_error` if provided, or silently ignores by default.
**How to avoid:** Always pass `on_error=<logging callback>` to `Path.walk()`. Log the error, increment an `errors` counter in stats, and continue.

### Pitfall 4: Paths Stored with Mixed Separators (Windows)
**What goes wrong:** The same file appears as a duplicate because `C:\foo\bar` and `C:/foo/bar` are treated as different paths.
**Why it happens:** On Windows, `Path` resolves forward/back slashes differently depending on how the path was constructed.
**How to avoid:** Normalize all paths to `str(path.resolve())` before storing or comparing. Use `path.resolve()` in both scan and DB lookup.

### Pitfall 5: `synchronize_session` on Bulk Delete
**What goes wrong:** SQLAlchemy raises an error or the session becomes stale after bulk deletion.
**Why it happens:** `session.query(File).filter(...).delete()` with default `synchronize_session="evaluate"` fails for `IN` clauses on some backends.
**How to avoid:** Use `synchronize_session="fetch"` for the bulk delete of missing paths.

### Pitfall 6: IndexRun Left in "running" Status on Crash
**What goes wrong:** The `index_runs` table accumulates stale "running" records if the process crashes.
**Why it happens:** `finish_run()` is never called when an unhandled exception aborts the crawl.
**How to avoid:** Wrap the entire crawl in a try/finally block, calling `finish_run(session, run, stats, failed=True)` in the `finally` clause.

## Code Examples

### Full Scan Loop Skeleton
```python
# Source: Python docs Path.walk + hashlib.file_digest patterns
from pathlib import Path
import fnmatch, hashlib, logging

logger = logging.getLogger(__name__)

def scan(root: Path, exclusions: list[str]) -> dict[str, dict]:
    """Returns {normalized_path: {hash, mtime, size}} for all discovered files."""
    results = {}
    def on_error(err):
        logger.warning("Scan error skipped: %s", err)

    for dirpath, dirs, files in root.walk(on_error=on_error):
        dirs[:] = [
            d for d in dirs
            if not any(fnmatch.fnmatch(d, pat) for pat in exclusions)
        ]
        for filename in files:
            if any(fnmatch.fnmatch(filename, pat) for pat in exclusions):
                continue
            filepath = dirpath / filename
            try:
                stat = filepath.stat()
                results[str(filepath.resolve())] = {
                    "mtime": stat.st_mtime,
                    "size": stat.st_size,
                    # Hash computed lazily in CrawlService based on mtime comparison
                }
            except OSError as e:
                logger.warning("Stat error on %s: %s", filepath, e)
    return results
```

### Crawl Config JSON (example `data/crawl_config.json`)
```json
{
  "paths": [
    "D:/Documents",
    "D:/Projects",
    "/mnt/nas/photos"
  ],
  "exclusions": [
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    ".idea",
    ".vscode",
    "*.egg-info",
    "dist",
    "build",
    ".mypy_cache",
    ".pytest_cache",
    "Thumbs.db",
    ".DS_Store"
  ]
}
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `os.walk()` + string paths | `Path.walk()` + Path objects | Python 3.12 (2023) | Cleaner API, no `os.path.join`, same performance |
| Manual chunked hash loop | `hashlib.file_digest()` | Python 3.11 (2022) | Stdlib-correct streaming, no boilerplate |
| SELECT + conditional INSERT/UPDATE | `INSERT ON CONFLICT DO UPDATE` | SQLite 3.24 / SQLAlchemy 1.4+ | Atomic upsert, no race condition |
| `os.scandir()` raw | `Path.walk(on_error=...)` | Python 3.12 | Error handling integrated |

**Deprecated/outdated:**
- `os.walk()` with string paths: Not wrong, but unnecessary on Python 3.12+ when Path objects are preferred.
- `hashlib.sha256(f.read()).hexdigest()`: Works but loads entire file into memory — never use for large files.

## Open Questions

1. **FastAPI trigger mechanism for crawl**
   - What we know: Phase 6 is only the crawler logic itself; the trigger (HTTP endpoint vs CLI vs scheduled job) is not specified in CRAWL-01 through CRAWL-04.
   - What's unclear: Should the crawl be triggered by a `POST /api/crawl` endpoint, a CLI script, or both?
   - Recommendation: Implement `CrawlService` as a pure service class (no FastAPI dependency). Add a thin `POST /api/crawl` endpoint that calls it synchronously for now. Background task scheduling is a v2 concern (real-time watching is explicitly out of scope per REQUIREMENTS.md).

2. **Config file missing on first run**
   - What we know: `crawl_config.json` won't exist on fresh installs.
   - What's unclear: Should the crawler silently skip (no paths) or raise an error?
   - Recommendation: If `CRAWL_CONFIG_PATH` is set but file missing, raise `FileNotFoundError`. If using the default path and file missing, log a warning and return with empty stats (zero files crawled) — allows the server to start without a config.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 9.0.x |
| Config file | `backend/pyproject.toml` (`[tool.pytest.ini_options]`) |
| Quick run command | `uv run --directory backend pytest tests/crawl/ -x -q` |
| Full suite command | `uv run --directory backend pytest -x -q` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| CRAWL-01 | Given configured paths, all files are discovered recursively | unit | `uv run --directory backend pytest tests/crawl/test_scanner.py -x -q` | ❌ Wave 0 |
| CRAWL-01 | Multi-root scan returns union of both path trees | unit | `uv run --directory backend pytest tests/crawl/test_scanner.py::test_multi_root -x -q` | ❌ Wave 0 |
| CRAWL-02 | `.git`, `node_modules`, `__pycache__` dirs not traversed or stored | unit | `uv run --directory backend pytest tests/crawl/test_scanner.py::test_exclusions -x -q` | ❌ Wave 0 |
| CRAWL-02 | Files matching exclusion filename patterns not returned | unit | `uv run --directory backend pytest tests/crawl/test_scanner.py::test_file_exclusions -x -q` | ❌ Wave 0 |
| CRAWL-03 | Second crawl on unchanged files produces zero DB writes | unit | `uv run --directory backend pytest tests/crawl/test_service.py::test_unchanged_skipped -x -q` | ❌ Wave 0 |
| CRAWL-03 | Modified file (changed content) updates content_hash and updated_at | unit | `uv run --directory backend pytest tests/crawl/test_service.py::test_modified_file -x -q` | ❌ Wave 0 |
| CRAWL-04 | File deleted from disk causes File row removal from DB | unit | `uv run --directory backend pytest tests/crawl/test_service.py::test_deleted_file -x -q` | ❌ Wave 0 |
| CRAWL-04 | Cascade delete removes associated Chunk rows | unit | `uv run --directory backend pytest tests/crawl/test_service.py::test_cascade_delete -x -q` | ❌ Wave 0 |
| All | index_runs row created with correct stats (new/modified/deleted/unchanged) | unit | `uv run --directory backend pytest tests/crawl/test_service.py::test_index_run_stats -x -q` | ❌ Wave 0 |
| All | index_runs status="failed" on crash, finished_at set | unit | `uv run --directory backend pytest tests/crawl/test_service.py::test_index_run_failure -x -q` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `uv run --directory backend pytest tests/crawl/ -x -q`
- **Per wave merge:** `uv run --directory backend pytest -x -q`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `backend/tests/crawl/__init__.py` — package marker
- [ ] `backend/tests/crawl/conftest.py` — `tmp_path`-based test trees, in-memory DB session (reuse pattern from `tests/db/conftest.py`)
- [ ] `backend/tests/crawl/test_config.py` — covers CRAWL-01 config loading
- [ ] `backend/tests/crawl/test_scanner.py` — covers CRAWL-01, CRAWL-02
- [ ] `backend/tests/crawl/test_service.py` — covers CRAWL-03, CRAWL-04, IndexRun
- [ ] `backend/app/crawl/__init__.py` — package marker
- [ ] Framework install: already present (`pytest>=9.0.2` in dev dependencies)

## Sources

### Primary (HIGH confidence)
- Python 3.12 official docs (pathlib.Path.walk) — https://docs.python.org/3/library/pathlib.html#pathlib.Path.walk
- Python 3.11 official docs (hashlib.file_digest) — https://docs.python.org/3/library/hashlib.html
- SQLAlchemy 2.0 official docs (SQLite upsert) — https://docs.sqlalchemy.org/en/20/dialects/sqlite.html#insert-on-conflict-upsert
- Project source (models.py, base.py, alembic migration) — cascade delete confirmed in `chunks` FK definition
- pathspec PyPI page — https://pypi.org/project/pathspec/ (v1.0.4, released 2026-01-27)

### Secondary (MEDIUM confidence)
- Python.org discussion on Path.walk() iterative implementation — https://discuss.python.org/t/using-iterative-filesystem-walk-instead-of-recursive/21955
- Python.org discussion on hashlib.file_digest with Path objects — https://discuss.python.org/t/hashlib-file-digest-should-take-a-pathlib-path-object-to-compute-a-hash-of-file-in-the-filesystem/25995
- SQLAlchemy 2.0 GitHub discussion on bulk upsert — https://github.com/sqlalchemy/sqlalchemy/discussions/11494

### Tertiary (LOW confidence)
- None — all critical claims verified with official sources.

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all tools are stdlib or already installed; versions verified via pyproject.toml and PyPI
- Architecture: HIGH — patterns verified against official Python and SQLAlchemy docs; cascade behavior confirmed in existing schema
- Pitfalls: HIGH (Windows mtime: MEDIUM) — most pitfalls verified; mtime precision on Windows is documented behavior but not tested in this project yet

**Research date:** 2026-03-08
**Valid until:** 2026-09-08 (stable stdlib APIs; 6-month shelf life)
