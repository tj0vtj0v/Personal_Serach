---
phase: 16-ssh-source-connector
plan: "01"
subsystem: indexer
tags: [ssh, paramiko, connector, credentials, embedding]
dependency_graph:
  requires: []
  provides: [SSHSourceConnector, RemoteFileInfo, load_ssh_creds, EmbedPipeline.delete_file_vectors]
  affects: [backend/app/indexer/connector.py, backend/app/indexer/embedding.py]
tech_stack:
  added: [paramiko==4.0.0]
  patterns: [SSH/SFTP file download to temp dir, env-var-first credential loading, idempotent Qdrant point deletion]
key_files:
  created:
    - backend/app/indexer/ssh_creds.py
    - backend/tests/indexer/test_ssh_creds.py
  modified:
    - backend/app/indexer/connector.py
    - backend/app/indexer/embedding.py
    - backend/tests/indexer/test_connector.py
    - backend/tests/indexer/test_service.py
    - backend/pyproject.toml
    - .gitignore
decisions:
  - "paramiko 4.0.0 installed (latest within >=3.5,<5 constraint)"
  - "SSHClient.connect() always passes look_for_keys=False, allow_agent=False — prevents agent/key discovery"
  - "SSHSourceConnector._walk_remote() skips symlinks via stat.S_ISLNK check — safety boundary"
  - "load_ssh_creds() env vars take priority over JSON file; raises KeyError if neither found"
  - "delete_file_vectors() no-ops on empty list — avoids unnecessary Qdrant round-trips"
metrics:
  duration: "4 minutes"
  completed: "2026-03-18"
  tasks_completed: 2
  files_changed: 8
---

# Phase 16 Plan 01: SSH Connector Infrastructure Summary

**One-liner:** paramiko-based SSHSourceConnector with SFTP file download, env-var-priority credential loader, and EmbedPipeline.delete_file_vectors() for deletion support.

## What Was Built

### Task 1: SSHSourceConnector + ssh_creds.py (commit: 4b9c59b)

**connector.py additions:**
- `RemoteFileInfo` dataclass: `(local_path: Path, remote_canonical: str, remote_mtime: float, remote_size: int)`
- `SSHSourceConnector` class with:
  - `discover()` — creates temp dir, connects via paramiko, stamps hostname if absent, walks SFTP tree, returns `list[RemoteFileInfo]`
  - `_walk_remote()` — recursively walks SFTP, skips symlinks (`S_ISLNK`), recurses into dirs (`S_ISDIR`), downloads regular files (`S_ISREG`); preserves remote path structure in temp dir
  - `cleanup()` — removes temp directory
  - Always uses `look_for_keys=False, allow_agent=False`; client closed in `finally` block

**ssh_creds.py (new):**
- `load_ssh_creds(source_id: int) -> dict`
- Priority: `SSH_<id>_HOST` env vars → `data/ssh_credentials.json` → `KeyError`
- PORT defaults to 22 when not set; key_path/password normalized to `None` when empty

**.gitignore:** Added `backend/data/ssh_credentials.json` entry.

**Tests (15 passing):** mock SSHClient via `unittest.mock.patch`, SFTPAttributes as MagicMock, covers: discover, hostname stamp, canonical paths, symlink skip, connect params, exception/close, env var loading, JSON fallback, missing creds.

### Task 2: EmbedPipeline.delete_file_vectors() (commit: 5f561a7)

**embedding.py additions:**
- Import `PointIdsList` from `qdrant_client.models`
- `delete_file_vectors(vector_ids: list[str]) -> None` — no-op if empty, else calls `client.delete(collection_name=COLLECTION_NAME, points_selector=PointIdsList(points=vector_ids))`

**Tests (2 new in test_service.py):** `test_delete_file_vectors_empty_list` and `test_delete_file_vectors_calls_qdrant` — both mock `_client` directly via `EmbedPipeline.__new__`.

## Verification

```
40 passed (excluding test_router.py which requires live Qdrant — pre-existing)
paramiko 4.0.0 importable
SSHSourceConnector, RemoteFileInfo importable from app.indexer.connector
load_ssh_creds importable from app.indexer.ssh_creds
EmbedPipeline.delete_file_vectors() exists and tested
backend/data/ssh_credentials.json in .gitignore
```

## Deviations from Plan

None — plan executed exactly as written.

## Deferred Items

- `test_router.py::test_manual_trigger` fails when Qdrant is not running — pre-existing issue, unrelated to this plan. Logged for awareness; not introduced by these changes.

## Self-Check: PASSED

Files verified:
- backend/app/indexer/connector.py — exists, contains SSHSourceConnector and RemoteFileInfo
- backend/app/indexer/ssh_creds.py — exists, contains load_ssh_creds
- backend/app/indexer/embedding.py — exists, contains delete_file_vectors
- backend/tests/indexer/test_ssh_creds.py — exists
- Commits 4b9c59b and 5f561a7 — confirmed in git log
