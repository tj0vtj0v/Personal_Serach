# Phase 16: SSH Source Connector - Research

**Researched:** 2026-03-17
**Domain:** paramiko SFTP, Python SSH file transfer, incremental indexing with remote paths
**Confidence:** HIGH

## Summary

Phase 16 adds an `SSHSourceConnector` that discovers files on remote hosts via SFTP and downloads them to a temporary local path before feeding them through the existing indexing pipeline unchanged. The `LocalSourceConnector` (Phase 12) already established the connector contract: a `discover()` method returning `list[Path]`. The SSH variant must return the same type — local `Path` objects pointing to temporary files — so `IndexerService.run_source()` needs zero changes to its processing loop.

The core library is paramiko 4.0.0 (released August 2025). The API for `SSHClient` and `SFTPClient` is stable and well-documented. The primary engineering challenges are: (1) recursive remote directory traversal using `listdir_attr` + `S_ISDIR`, (2) credential storage — SSH credentials cannot go in the `Source` row alongside other source metadata without encryption; the design decision is to store them in env-var-backed config or a JSON secrets file outside the DB, (3) deletion detection — the `IndexerService.run_source()` currently has NO logic for removing stale `File` rows when a file disappears from disk/remote; this gap must be addressed in this phase per the success criteria ("deleted remote files are detected").

The recommended approach: download each discovered remote file to a `tempfile.TemporaryDirectory` scoped to the connector's lifetime, return those local `Path` objects to `IndexerService`, and clean up the temp dir after `run_source()` returns. Credential storage uses env vars (`SSH_<SOURCE_ID>_HOST`, `SSH_<SOURCE_ID>_USER`, `SSH_<SOURCE_ID>_KEY_PATH`, `SSH_<SOURCE_ID>_PASSWORD`) or a JSON credential store at `data/ssh_credentials.json` that is gitignored. The `Source.path` field stores the remote path in the form `user@host:/remote/path` — consistent with how SSH sources are already conceptualized in `CreateSourceRequest`.

**Primary recommendation:** Use `paramiko>=3.5,<5` (avoid pinning to exactly 4.0.0 to absorb patch releases), download to `TemporaryDirectory`, implement recursive walk with `stat.S_ISDIR(attr.st_mode)`, use `AutoAddPolicy` for host key handling (acceptable for a personal/local-network tool), store credentials outside the DB.

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| SRCS-02 | Indexer can pull files from remote hosts via SSH/SFTP and process them through the local indexing pipeline (SSHSourceConnector using paramiko) | paramiko SFTPClient.get() downloads to temp path; LocalSourceConnector pattern establishes the contract |
</phase_requirements>

---

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| paramiko | `>=3.5,<5` | SSH/SFTP client — SSHClient + SFTPClient | The requirements doc explicitly names paramiko; 4.0.0 is the stable Aug 2025 release; 3.5.x is the latest 3.x LTS if DSA compat is needed (not needed here) |
| Python stdlib `tempfile` | stdlib | `TemporaryDirectory` for staging downloaded files | No extra dep; context-manager lifecycle; already used by clip_pipeline and image_router |
| Python stdlib `stat` | stdlib | `stat.S_ISDIR(mode)` for distinguishing files from dirs during SFTP walk | Standard pattern; paramiko SFTPAttributes exposes `st_mode` |
| Python stdlib `pathlib` | stdlib | `Path` for local temp file paths | Matches `discover()` return type contract |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `cryptography` | auto-installed by paramiko | Underlying crypto for paramiko | Installed transitively; no direct import needed |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| paramiko direct | pysftp | pysftp is unmaintained and broke on paramiko 4.0 (removed DSSKey); use paramiko directly |
| env var credentials | DB-stored encrypted creds | DB encryption adds significant complexity for a personal tool; env vars are sufficient and keep secrets out of SQLite |
| TemporaryDirectory per-file | NamedTemporaryFile per-file | TemporaryDirectory lifetime matches connector lifetime; cleaner bulk cleanup; matches how clip_pipeline and image_router use temp files |

**Installation:**
```bash
uv add "paramiko>=3.5,<5"
```
(Add to `pyproject.toml` `dependencies` list: `"paramiko>=3.5,<5"`)

---

## Architecture Patterns

### How SSHSourceConnector Fits Into the Existing Design

The existing `LocalSourceConnector` contract:
```python
class LocalSourceConnector:
    def __init__(self, source: Source, session: Session) -> None: ...
    def discover(self) -> list[Path]: ...
```

`IndexerService.run_source()` does:
```python
connector = LocalSourceConnector(source, self._session)
files = connector.discover()
for file_path in files:
    self._process_file(file_path, source_id)
```

`SSHSourceConnector` must satisfy the same `discover() -> list[Path]` interface, returning local temp paths. The `IndexerService` dispatches based on `source.source_type`:

```python
if source.source_type == "ssh":
    connector = SSHSourceConnector(source, self._session, creds=load_ssh_creds(source.id))
else:
    connector = LocalSourceConnector(source, self._session)
```

### Recommended Project Structure Changes
```
backend/app/indexer/
├── connector.py          # Add SSHSourceConnector alongside LocalSourceConnector
├── ssh_creds.py          # NEW: credential loader (env vars or JSON file)
├── service.py            # Modify: dispatch by source_type, add deletion cleanup
tests/indexer/
├── test_connector.py     # Add SSH connector tests (mock SSHClient)
├── test_ssh_creds.py     # NEW: credential loading tests
```

### Pattern 1: SSHSourceConnector with TemporaryDirectory

```python
# Source: paramiko docs https://docs.paramiko.org/en/stable/api/client.html
import stat
import tempfile
import logging
from pathlib import Path
from sqlalchemy.orm import Session
import paramiko

from app.db.models import Source
from app.crawl.config import DEFAULT_EXCLUSIONS

logger = logging.getLogger(__name__)


class SSHSourceConnector:
    """Discovers and downloads files from a remote host via SFTP."""

    def __init__(self, source: Source, session: Session, creds: dict) -> None:
        self._source = source
        self._session = session
        self._creds = creds  # keys: host, port, username, key_path or password
        self._tmpdir: tempfile.TemporaryDirectory | None = None

    def discover(self) -> list[Path]:
        """
        Connect via SFTP, walk remote path, download all eligible files to a
        TemporaryDirectory, and return local Path objects.
        Stamps hostname on first run (matching LocalSourceConnector behaviour).
        """
        self._tmpdir = tempfile.TemporaryDirectory(prefix="pssearch_ssh_")
        tmp = Path(self._tmpdir.name)

        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        client.connect(
            hostname=self._creds["host"],
            port=self._creds.get("port", 22),
            username=self._creds["username"],
            key_filename=self._creds.get("key_path"),
            password=self._creds.get("password"),
            look_for_keys=False,
            allow_agent=False,
        )

        if self._source.hostname is None:
            self._source.hostname = self._creds["host"]
            self._session.flush()

        try:
            sftp = client.open_sftp()
            local_paths = []
            self._walk_remote(sftp, self._source.path, tmp, local_paths)
            sftp.close()
        finally:
            client.close()

        return local_paths

    def cleanup(self) -> None:
        """Remove temp directory. Call after IndexerService finishes."""
        if self._tmpdir is not None:
            self._tmpdir.cleanup()
            self._tmpdir = None

    def _walk_remote(
        self,
        sftp: "paramiko.SFTPClient",
        remote_path: str,
        local_base: Path,
        results: list[Path],
    ) -> None:
        for attr in sftp.listdir_attr(remote_path):
            if attr.filename in DEFAULT_EXCLUSIONS:
                continue
            remote_child = f"{remote_path.rstrip('/')}/{attr.filename}"
            if stat.S_ISDIR(attr.st_mode):
                self._walk_remote(sftp, remote_child, local_base, results)
            else:
                # Preserve relative structure: remote /data/docs/a.txt → tmp/data/docs/a.txt
                rel = remote_child.lstrip("/")
                local_path = local_base / rel
                local_path.parent.mkdir(parents=True, exist_ok=True)
                try:
                    sftp.get(remote_child, str(local_path))
                    results.append(local_path)
                except OSError as exc:
                    logger.warning("SFTP download failed for %s: %s", remote_child, exc)
```

### Pattern 2: Credential Loading

SSH credentials cannot be stored in the `Source` DB row without encryption — the `sources` table is unencrypted SQLite. Use env vars (per source_id) as the primary mechanism:

```python
# backend/app/indexer/ssh_creds.py
import json
import os
from pathlib import Path

_CREDS_FILE = Path("data/ssh_credentials.json")


def load_ssh_creds(source_id: int) -> dict:
    """
    Load SSH credentials for a given source_id.
    Priority: env vars > data/ssh_credentials.json
    Raises KeyError if no credentials found.
    """
    prefix = f"SSH_{source_id}_"
    host = os.getenv(f"{prefix}HOST")
    if host:
        return {
            "host": host,
            "port": int(os.getenv(f"{prefix}PORT", "22")),
            "username": os.getenv(f"{prefix}USER", ""),
            "key_path": os.getenv(f"{prefix}KEY_PATH"),
            "password": os.getenv(f"{prefix}PASSWORD"),
        }

    if _CREDS_FILE.exists():
        data = json.loads(_CREDS_FILE.read_text())
        entry = data.get(str(source_id))
        if entry:
            return entry

    raise KeyError(f"No SSH credentials found for source_id={source_id}")
```

The `data/ssh_credentials.json` file must be added to `.gitignore`.

### Pattern 3: IndexerService Dispatch by source_type

```python
# In service.py run_source(), replace hard-coded LocalSourceConnector:
if source.source_type == "ssh":
    from app.indexer.ssh_creds import load_ssh_creds
    creds = load_ssh_creds(source.id)
    connector = SSHSourceConnector(source, self._session, creds=creds)
else:
    connector = LocalSourceConnector(source, self._session)
```

### Pattern 4: Deletion Detection (Required by Success Criteria #3)

The current `IndexerService.run_source()` has no deletion detection. When a file disappears from a source (local OR remote), its `File` row remains in SQLite indefinitely. Phase 16 must add this.

The approach: after discovery, compare discovered paths against all `File` rows for this `source_id`. Any `File` row whose path is not in the discovered set gets deleted (cascade removes `Chunk` rows and Qdrant vectors via the vector_id on the chunk).

For SSH sources, paths are stored as the remote canonical path (not the temp path). The `File.path` for an SSH file should be stored as `ssh://<host><remote_path>` (or `<host>:<remote_path>`) so search results display the correct remote attribution.

```python
# After files = connector.discover(), before the processing loop:
discovered_paths = {_canonical_path(f, source) for f in files}
stale_files = (
    self._session.query(File)
    .filter_by(source_id=source_id)
    .filter(File.path.notin_(discovered_paths))
    .all()
)
for stale in stale_files:
    self._session.delete(stale)  # cascade deletes Chunk rows
self._session.flush()
```

**CRITICAL PATH CANONICALIZATION:** For SSH sources, `_process_file()` receives a local temp path. The `File.path` stored in the DB must be the **remote canonical path**, not the temp path, so that:
1. Deletion detection compares against the right thing on next run
2. Search results show `user@host:/path/to/file` not `/tmp/pssearch_ssh_xxx/...`
3. The file path in Qdrant payloads matches the DB

This means `SSHSourceConnector.discover()` must return a mapping or the `IndexerService` must be extended. Two valid approaches:
- **Approach A (simpler):** `discover()` returns `list[tuple[Path, str]]` where the second element is the remote canonical path. `IndexerService._process_file()` takes an optional `canonical_path` parameter for what goes into `File.path`.
- **Approach B (no IndexerService changes):** Embed canonical path metadata in the temp file's parent dir name or a sidecar file, and override `File.path` in a post-processing step.

**Approach A is recommended** — it is explicit and requires a small, clean change to `_process_file()`.

### Pattern 5: Remote Path Format in `Source.path`

The `Source.path` field currently stores bare local paths (e.g., `D:/my/folder`). For SSH sources, store the remote path as-is (e.g., `/home/user/documents`) and keep credentials separate (the credential loader is keyed by `source_id`). The `Source.hostname` field stores the remote hostname (stamped by the connector). The canonical path for `File.path` becomes `<hostname>:<remote_path>`.

### Anti-Patterns to Avoid
- **Storing credentials in Source row:** The `sources` table is plain SQLite — no at-rest encryption. Passwords or key paths in the DB are a security risk.
- **Keeping paramiko SSHClient open across multiple calls:** Open one connection per `discover()` call; close it in a `finally` block to avoid leaked connections.
- **Using pysftp:** pysftp is unmaintained and incompatible with paramiko 4.0 (removed `DSSKey` class broke pysftp even for non-DSA users).
- **Storing temp paths in File.path:** Temp paths are ephemeral; the DB would become invalid on next run.
- **Skipping deletion detection:** The success criteria explicitly require it. The current `IndexerService` does not implement it.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| SSH protocol | Custom SSH client | `paramiko.SSHClient` | SSH is complex: key negotiation, cipher selection, channel multiplexing |
| SFTP file transfer | Manual TCP socket reads | `SFTPClient.get()` | SFTP has packet fragmentation, prefetch, checksums |
| Recursive SFTP walk | Custom protocol parser | `SFTPClient.listdir_attr()` + `stat.S_ISDIR()` | listdir_attr returns full stat info; no extra round-trips needed |
| Temp file cleanup | Manual `os.unlink()` | `tempfile.TemporaryDirectory` as context manager | Context manager guarantees cleanup even on exception |
| Host key fingerprinting | Manual key comparison | `paramiko.AutoAddPolicy()` | Acceptable for personal LAN tool; production would use `RejectPolicy` + manual accept |

**Key insight:** The most dangerous hand-roll temptation is implementing SFTP walking without `stat.S_ISDIR` — callers that just try `listdir_attr` on every entry will crash on symlinks and files.

---

## Common Pitfalls

### Pitfall 1: paramiko 4.0 vs 3.x API Compatibility
**What goes wrong:** paramiko 4.0.0 removed `DSSKey` entirely. Any code importing `paramiko.DSSKey` or any library that does (e.g., pysftp) will fail with `AttributeError`.
**Why it happens:** DSA/DSS keys were removed as cryptographically obsolete.
**How to avoid:** Do not use pysftp. Import only `paramiko.SSHClient`, `paramiko.AutoAddPolicy`, `paramiko.RSAKey`, `paramiko.Ed25519Key`. Use `>=3.5,<5` constraint so both 3.x and 4.x work.
**Warning signs:** `AttributeError: module 'paramiko' has no attribute 'DSSKey'` in test output.

### Pitfall 2: Temp Paths Stored as File.path
**What goes wrong:** `File.path` is stored as the TemporaryDirectory path (`/tmp/pssearch_ssh_abc/home/user/doc.pdf`). On next run, the temp dir is gone, `_needs_reindex()` calls `path.stat()` and raises `FileNotFoundError`.
**Why it happens:** `_process_file()` calls `path.stat()` directly on the `Path` argument.
**How to avoid:** Use canonical path (remote form `hostname:/remote/path`) for `File.path` in DB, and separate temp path for actual file I/O in `_process_file()`.
**Warning signs:** `FileNotFoundError` on second index run for SSH sources.

### Pitfall 3: No Deletion Detection
**What goes wrong:** Remote files that are renamed or deleted leave orphaned `File` and `Chunk` rows. Those rows continue appearing in search results with broken paths.
**Why it happens:** The current `IndexerService.run_source()` loop only processes discovered files; it never queries for `File` rows that were NOT discovered.
**How to avoid:** Add post-discovery stale-file cleanup: query `File` rows for `source_id`, diff against discovered set, delete orphans.
**Warning signs:** Deleted remote files still appear in search results after re-index.

### Pitfall 4: SSHClient Not Closed on Exception
**What goes wrong:** If `_walk_remote` or a download fails, the `SSHClient` stays open. On Linux, file descriptors accumulate. Paramiko has a 10-second keepalive interval — connections may linger for minutes.
**Why it happens:** Not using `try/finally` around the SFTP operations.
**How to avoid:** Always wrap `sftp` operations in `try/finally: client.close()`.
**Warning signs:** `paramiko.ssh_exception.SSHException: SSH session not active` on subsequent calls.

### Pitfall 5: SFTP listdir_attr on Symlinks
**What goes wrong:** Symlinks to directories return `S_ISLNK` mode, not `S_ISDIR`. Recursive walk skips them silently or, worse, follows them into infinite loops.
**Why it happens:** `listdir_attr` by default does NOT follow symlinks (returns lstat info).
**How to avoid:** Check both `stat.S_ISDIR(attr.st_mode)` and `stat.S_ISLNK(attr.st_mode)` — symlinks pointing to directories can be followed using `sftp.stat(path)` (which does follow symlinks) if desired. For safety, skip symlinks entirely in the initial implementation.
**Warning signs:** Directories that are symlinks do not appear in discovery output.

### Pitfall 6: `look_for_keys=True` Picks Up Unintended Keys
**What goes wrong:** With `look_for_keys=True` (default), paramiko scans `~/.ssh/` for any private key and attempts to use it. This causes unexpected auth behaviors when the wrong key is tried first, leading to lockouts on servers with `MaxAuthTries=3`.
**Why it happens:** Default paramiko behavior is to discover all keys.
**How to avoid:** Always pass `look_for_keys=False, allow_agent=False` and explicitly provide either `key_filename` or `password`.
**Warning signs:** Auth failures that "shouldn't happen" when credentials look correct.

---

## Code Examples

### Minimal SFTP Connection + Walk (Verified Pattern)
```python
# Source: https://docs.paramiko.org/en/stable/api/client.html
import stat
import paramiko

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(
    hostname="192.168.1.100",
    username="alice",
    key_filename="/home/bob/.ssh/id_ed25519",
    look_for_keys=False,
    allow_agent=False,
)
sftp = client.open_sftp()

def list_remote_recursive(sftp, remote_path):
    """Yield all regular file paths under remote_path."""
    for attr in sftp.listdir_attr(remote_path):
        child = f"{remote_path.rstrip('/')}/{attr.filename}"
        if stat.S_ISDIR(attr.st_mode):
            yield from list_remote_recursive(sftp, child)
        elif stat.S_ISREG(attr.st_mode):
            yield child

sftp.close()
client.close()
```

### Downloading to Temp Directory
```python
# Source: https://docs.paramiko.org/en/latest/api/sftp.html (SFTPClient.get)
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory(prefix="pssearch_ssh_") as tmpdir:
    local_path = Path(tmpdir) / "doc.pdf"
    local_path.parent.mkdir(parents=True, exist_ok=True)
    sftp.get("/remote/path/doc.pdf", str(local_path))
    # process local_path ...
# tmpdir and all contents are cleaned up here
```

### Stale File Deletion After Discovery
```python
# In IndexerService.run_source(), after connector.discover():
discovered_canonical = set(...)  # set of canonical path strings for this source

stale = (
    self._session.query(File)
    .filter_by(source_id=source_id)
    .filter(File.path.notin_(discovered_canonical))
    .all()
)
for f in stale:
    self._session.delete(f)  # CASCADE removes Chunk rows
self._session.flush()
```

### _needs_reindex for SSH Files
For SSH files, `_needs_reindex` cannot call `path.stat()` on the local temp file after the temp dir is cleaned up. The approach:
- Pass the temp `Path` for I/O (hash computation, extraction)
- Pass the `mtime` and `size` from `SFTPAttributes.st_mtime` and `SFTPAttributes.st_size` retrieved during the remote walk
- `_needs_reindex` compares against stored `File.mtime` and `File.content_hash`

This means `_needs_reindex` needs to accept an optional `(mtime, size)` override, or we pass the temp path and let it `stat()` the local copy (the local copy has the same content, and `st_mtime` from the downloaded file will differ from the remote).

**Recommended:** Use remote `SFTPAttributes.st_mtime` as the canonical mtime value stored in `File.mtime`. Pass it explicitly through a `RemoteFileInfo` dataclass alongside the local temp path. `_needs_reindex` compares `SFTPAttributes.st_mtime` against `File.mtime`, and if different, computes hash of the local temp file.

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| pysftp wrapper | paramiko direct | Aug 2025 (paramiko 4.0 removed DSSKey broke pysftp) | Don't use pysftp |
| DSA/DSS keys | RSA or Ed25519 | paramiko 4.0 dropped DSA | Use Ed25519 or RSA only |
| paramiko `exec_command` for file ops | SFTPClient | Always recommended | `exec_command` is for running commands, not file transfer |

**Deprecated/outdated:**
- `pysftp`: Last release 2016, broken on paramiko 4.0 — do not use.
- `paramiko.DSSKey`: Removed in paramiko 4.0 — use `Ed25519Key` or `RSAKey`.

---

## Open Questions

1. **Credential UX: how does the user actually register SSH credentials?**
   - What we know: The `CreateSourceRequest` schema has `path` and `source_type` fields; no credential fields.
   - What's unclear: Do we add credential fields to the create-source API and store them (encrypted?) in the DB, or do we require manual env var setup?
   - Recommendation: For this phase, use a separate endpoint `POST /admin/sources/{id}/ssh-credentials` that writes to `data/ssh_credentials.json`. This avoids storing secrets in the DB without encryption and keeps the scope contained. The directory manager UI can add a "Configure SSH" button.

2. **`_needs_reindex` with remote mtime**
   - What we know: `SFTPAttributes.st_mtime` is a Unix timestamp; `File.mtime` stores a float. They are compatible.
   - What's unclear: Whether SFTP servers always provide accurate `st_mtime` or if some set it to 0.
   - Recommendation: Treat `st_mtime == 0` as "unknown" — always re-index those files.

3. **Qdrant vector cleanup for deleted SSH files**
   - What we know: `File` cascade-deletes `Chunk` rows, but Qdrant vectors are **not** removed when a `Chunk` row is deleted (no DB trigger for Qdrant).
   - What's unclear: Whether Phase 12–16 ever implemented Qdrant vector cleanup on file deletion.
   - Recommendation: Add `EmbedPipeline.delete_chunks_for_file(file_id)` that calls `qdrant_client.delete(collection, points_selector)` before deleting the `File` row. This is a cross-cutting concern — if it wasn't done in Phase 12, Phase 16 is the right time since deletion detection is new.

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 9.x |
| Config file | `pyproject.toml` `[tool.pytest.ini_options]` testpaths = ["tests"] |
| Quick run command | `pytest tests/indexer/test_connector.py -x` |
| Full suite command | `pytest tests/ -x` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| SRCS-02 | `SSHSourceConnector.discover()` returns local `Path` list for remote files | unit | `pytest tests/indexer/test_connector.py::test_ssh_discover -x` | Wave 0 |
| SRCS-02 | SSH connector stamps `source.hostname` from creds on first run | unit | `pytest tests/indexer/test_connector.py::test_ssh_hostname_stamped -x` | Wave 0 |
| SRCS-02 | SSH connector returns remote canonical path format for `File.path` | unit | `pytest tests/indexer/test_connector.py::test_ssh_canonical_paths -x` | Wave 0 |
| SRCS-02 | Deleted remote files are removed from DB on next index run | unit | `pytest tests/indexer/test_service.py::test_stale_file_removed -x` | Wave 0 |
| SRCS-02 | SSH source appears in search results with hostname attribution | integration | `pytest tests/indexer/test_service.py::test_ssh_source_indexed -x` | Wave 0 |
| SRCS-02 | Credential loader reads from env vars with correct prefix | unit | `pytest tests/indexer/test_ssh_creds.py -x` | Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest tests/indexer/test_connector.py tests/indexer/test_ssh_creds.py -x`
- **Per wave merge:** `pytest tests/ -x`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `tests/indexer/test_connector.py` — add SSH connector tests (file exists but only has local tests; add SSH section)
- [ ] `tests/indexer/test_ssh_creds.py` — credential loader tests (new file)
- [ ] `tests/indexer/test_service.py` — add `test_stale_file_removed` and `test_ssh_source_indexed` (file exists; add new test functions)
- [ ] No new framework install needed — pytest already in dev dependencies

---

## Sources

### Primary (HIGH confidence)
- `https://docs.paramiko.org/en/stable/api/client.html` — SSHClient.connect() parameters, open_sftp()
- `https://docs.paramiko.org/en/latest/api/sftp.html` — SFTPClient methods: listdir_attr, stat, get, open
- `https://pypi.org/project/paramiko/` — Confirmed version 4.0.0 released August 4, 2025

### Secondary (MEDIUM confidence)
- `https://github.com/ryhsiao/pysftp/issues/10` — Confirmed pysftp broke on paramiko 4.0 (DSSKey removal); verified avoid pysftp
- `https://www.paramiko.org/changelog.html` — DSA key removal in 4.0 confirmed
- `https://gist.github.com/strny0/69e7598e9e36622d1b2fb9aec8b9b1b7` — Community recursive SFTP walk implementation using listdir_attr + S_ISDIR

### Tertiary (LOW confidence)
- None

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — paramiko API is stable, PyPI version confirmed
- Architecture: HIGH — based on direct codebase inspection (LocalSourceConnector pattern, IndexerService dispatch point, Source model schema)
- Pitfalls: HIGH for temp-path and deletion-detection issues (confirmed by reading `_needs_reindex` and `run_source` directly); MEDIUM for symlink handling (standard SFTP behavior, not verified against paramiko specifically)

**Research date:** 2026-03-17
**Valid until:** 2026-04-17 (paramiko is stable; fast-moving only if paramiko 5.0 drops)
