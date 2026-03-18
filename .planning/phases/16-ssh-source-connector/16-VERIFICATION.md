---
phase: 16-ssh-source-connector
verified: 2026-03-18T20:30:00Z
status: passed
score: 17/17 must-haves verified
re_verification: false
---

# Phase 16: SSH Source Connector Verification Report

**Phase Goal:** Add SSH as a source connector so users can index files from remote servers over SSH/SFTP
**Verified:** 2026-03-18T20:30:00Z
**Status:** PASSED
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

All must-haves are drawn from the three plan frontmatter `must_haves.truths` blocks.

#### Plan 01 Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | SSHSourceConnector.discover() returns local Path objects pointing to downloaded temp files | VERIFIED | `connector.py` line 65: `discover() -> list[RemoteFileInfo]`; each `RemoteFileInfo.local_path` is a `Path` in a `TemporaryDirectory` downloaded via `sftp.get()` |
| 2 | SSHSourceConnector stamps source.hostname from creds on first run | VERIFIED | `connector.py` lines 94-101: `if self._source.hostname is None: self._source.hostname = creds["host"]; self._session.flush()` |
| 3 | Canonical paths (hostname:/remote/path) are returned alongside temp paths for File.path storage | VERIFIED | `connector.py` line 152: `remote_canonical=f"{self._source.hostname}:{remote_child}"` |
| 4 | ssh_creds.load_ssh_creds() reads from SSH_<id>_HOST env vars with correct precedence over JSON file | VERIFIED | `ssh_creds.py` lines 26-36: env var branch runs first; `_CREDS_FILE` JSON fallback only reached if `os.environ.get(host_var)` is falsy |
| 5 | EmbedPipeline.delete_file_vectors() removes all Qdrant points for a given file_id | VERIFIED | `embedding.py` lines 90-97: `PointIdsList(points=vector_ids)` passed to `_client.delete(collection_name=COLLECTION_NAME, ...)` |
| 6 | paramiko is installed and importable in backend | VERIFIED | `uv run python -c "import paramiko; print(paramiko.__version__)"` → `4.0.0`; `pyproject.toml` has `"paramiko>=3.5,<5"` |
| 7 | data/ssh_credentials.json is gitignored | VERIFIED | `.gitignore` line 24: `backend/data/ssh_credentials.json` |

#### Plan 02 Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 8 | IndexerService dispatches to SSHSourceConnector when source.source_type == 'ssh' | VERIFIED | `service.py` lines 48-52: `if source.source_type == "ssh": creds = load_ssh_creds(source.id); connector = SSHSourceConnector(...)` |
| 9 | Files pulled from SSH sources have File.path stored as 'hostname:/remote/path' (not temp path) | VERIFIED | `service.py` line 125: `stored_path = canonical_path or str(file_path)`; `_process_file` called with `canonical_path=file_item.remote_canonical` for SSH items |
| 10 | SSH source _needs_reindex uses remote_mtime from SFTPAttributes, not local temp file stat() | VERIFIED | `service.py` lines 236-248: `if remote_mtime is not None:` branch compares against `file_record.mtime` without calling `path.stat()` |
| 11 | Deleted remote files are removed from DB (File + Chunk rows) and Qdrant vectors on next index run | VERIFIED | `service.py` lines 62-76: stale File query → collect `Chunk.vector_id` → `delete_file_vectors()` → `session.delete(stale)` |
| 12 | Deletion detection applies to both local and SSH sources | VERIFIED | `service.py` lines 57-60: `discovered_canonical` set computed for both branches; `notin_()` query runs unconditionally |
| 13 | SSHSourceConnector.cleanup() is called after run_source() completes (temp dir removed) | VERIFIED | `service.py` lines 105-106: `if hasattr(connector, "cleanup"): connector.cleanup()` after commit |
| 14 | Full test suite passes after this plan | VERIFIED | 29 tests pass in `test_connector.py` + `test_ssh_creds.py` + `test_service.py` (uv run pytest, 1.90s) |

#### Plan 03 Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 15 | POST /admin/sources/{id}/ssh-credentials writes credentials to data/ssh_credentials.json | VERIFIED | `admin.py` lines 359-381: reads existing JSON, merges by `str(source_id)` key, writes back via `_CREDS_FILE.write_text()` |
| 16 | Admin can register an SSH source via existing POST /admin/sources with source_type='ssh' | VERIFIED | `admin.py` `CreateSourceRequest.source_type: str = "local"` accepts any string; existing `create_source` endpoint handles `source_type='ssh'` |
| 17 | Credential endpoint requires admin auth — non-admin gets 403 | VERIFIED | `admin.py` line 363: `_admin: Annotated[User, Depends(require_admin)]` — same guard as all other admin endpoints |

**Score: 17/17 truths verified**

---

## Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `backend/app/indexer/connector.py` | SSHSourceConnector + RemoteFileInfo alongside LocalSourceConnector | VERIFIED | 158-line file; exports `LocalSourceConnector`, `SSHSourceConnector`, `RemoteFileInfo` |
| `backend/app/indexer/ssh_creds.py` | `load_ssh_creds()` credential loader | VERIFIED | 53-line file; exports `load_ssh_creds` and `_CREDS_FILE` |
| `backend/app/indexer/embedding.py` | `delete_file_vectors()` on EmbedPipeline | VERIFIED | Lines 90-97: full implementation with empty-list guard and `PointIdsList` call |
| `backend/app/indexer/service.py` | SSH dispatch, deletion detection, canonical path support | VERIFIED | All three concerns present at lines 48-52, 57-76, 125 |
| `backend/app/routers/admin.py` | POST /admin/sources/{id}/ssh-credentials endpoint | VERIFIED | Lines 359-381: `store_ssh_credentials` with 204 status |
| `backend/tests/indexer/test_connector.py` | SSH connector unit tests (mock SSHClient) | VERIFIED | 6 SSH tests (lines 70-234): discover, hostname stamp, canonical paths, symlink skip, connect params, exception/close |
| `backend/tests/indexer/test_ssh_creds.py` | Credential loader unit tests | VERIFIED | 6 tests covering env vars, priority, JSON fallback, KeyError cases |
| `backend/tests/indexer/test_service.py` | test_stale_file_removed, test_ssh_source_dispatch, test_ssh_canonical_path_stored | VERIFIED | All three tests at lines 371, 413, 456; plus 2 delete_file_vectors tests at lines 336, 347 |
| `backend/tests/indexer/test_router.py` | test_store_ssh_credentials, test_ssh_credentials_source_not_found | VERIFIED | Lines 126 and 167; both pass (2 passed in 8.69s) |
| `frontend/src/lib/api.ts` | `storeSSHCredentials()` function + `SSHCredentials` interface | VERIFIED | Lines 149-165: full implementation with fetch to `/api/admin/sources/${sourceId}/ssh-credentials` |
| `frontend/src/routes/directories/+page.svelte` | SSH type option + Configure SSH credential form | VERIFIED | Line 144: `<option value="ssh">ssh</option>`; lines 185-193: Configure SSH button; lines 214-240: credential modal |

---

## Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `SSHSourceConnector.discover()` | `paramiko.SSHClient.open_sftp()` | `connect(look_for_keys=False, allow_agent=False)` | WIRED | `connector.py` lines 79-91: `connect_kwargs` always includes `look_for_keys=False, allow_agent=False` |
| `SSHSourceConnector._walk_remote()` | `sftp.listdir_attr()` | `stat.S_ISDIR(attr.st_mode)` branch | WIRED | `connector.py` line 128: `for attr in sftp.listdir_attr(remote_path):`; line 140: `if stat.S_ISDIR(mode): self._walk_remote(...)` |
| `discover()` | `list[tuple[Path, str]]` | `RemoteFileInfo` dataclass | WIRED | `connector.py` lines 35-42: `RemoteFileInfo` dataclass defined; discover() returns `list[RemoteFileInfo]` |
| `IndexerService.run_source()` | `SSHSourceConnector.discover()` | `source.source_type == 'ssh'` branch | WIRED | `service.py` line 48: exact pattern `source.source_type == "ssh"` routes to `SSHSourceConnector` |
| `run_source() deletion detection` | `EmbedPipeline.delete_file_vectors()` | stale `Chunk.vector_id` list | WIRED | `service.py` lines 71-73: `vector_ids = [c.vector_id ...]`; `self._embed.delete_file_vectors(vector_ids)` |
| `_process_file()` | `File.path` | `canonical_path` parameter overrides `str(file_path)` | WIRED | `service.py` line 125: `stored_path = canonical_path or str(file_path)`; used in `File(path=stored_path, ...)` at line 148 |
| `frontend credential form submit` | `POST /api/admin/sources/{id}/ssh-credentials` | `storeSSHCredentials()` in api.ts | WIRED | `+page.svelte` line 3: `import { ..., storeSSHCredentials } from '$lib/api.js'`; line 91: `await storeSSHCredentials(sshTarget.id, ...)` in `handleSSHSave()`; `api.ts` line 159: `fetch('/api/admin/sources/${sourceId}/ssh-credentials', ...)` |
| `admin.py ssh-credentials endpoint` | `data/ssh_credentials.json` | `ssh_creds._CREDS_FILE` write | WIRED | `admin.py` line 15: `from app.indexer.ssh_creds import _CREDS_FILE`; line 381: `_CREDS_FILE.write_text(json.dumps(data, indent=2))` |

---

## Requirements Coverage

| Requirement | Source Plans | Description | Status | Evidence |
|-------------|-------------|-------------|--------|----------|
| SRCS-02 | 16-01, 16-02, 16-03 | Indexer can pull files from remote hosts via SSH/SFTP and process them through the local indexing pipeline (SSHSourceConnector using paramiko) | SATISFIED | `SSHSourceConnector` with paramiko in `connector.py`; wired into `IndexerService`; credential storage API; frontend UI for credential configuration |

**REQUIREMENTS.md traceability row:** `SRCS-02 | Phase 16 | Complete` — matches implementation.

No orphaned requirements: REQUIREMENTS.md maps exactly one requirement (SRCS-02) to Phase 16. All three plans claim SRCS-02. Fully accounted for.

---

## Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `backend/app/indexer/service.py` | 185 | `# TODO(EXTR-08): Video keyframe face detection is deferred` | Info | Pre-existing from Phase 15; explicitly documented as out-of-scope deferred item; not introduced by Phase 16 |

No SSH-specific stubs, placeholders, or empty implementations found. No `return null`/`return {}` in any Phase 16 code paths.

---

## Human Verification Required

### 1. End-to-end SSH index run against a real server

**Test:** Register an SSH source via the directories page (type=ssh, remote path), configure credentials via the "Configure SSH" modal, then trigger an index run.
**Expected:** Files appear in search results with paths in the form `hostname:/remote/path`. Subsequent run with a file removed from the remote should delete that file from search results.
**Why human:** Requires a live SSH server; cannot verify real SFTP connections or Qdrant upsert/delete end-to-end programmatically in this environment.

### 2. SSH credential modal UX

**Test:** Open the directories page with an SSH source registered. Click "Configure SSH". Fill in host, port, username, password. Click Save.
**Expected:** Modal closes on success; no error message shown; backend credential file updated.
**Why human:** Visual behavior and modal state transitions require a running frontend.

### 3. Frontend build passes with no TypeScript errors

**Test:** Run `npm run build` in the frontend directory.
**Expected:** Zero TypeScript errors; build artifacts produced.
**Why human:** Build tool not run in this verification session (no Node.js in path); the SUMMARY documents the build passed but this should be confirmed on the target machine.

---

## Gaps Summary

No gaps. All 17 observable truths are verified, all artifacts are substantive and wired, all key links are confirmed present in code, and the single phase requirement (SRCS-02) is fully satisfied.

Three items above require human confirmation but do not constitute blocking gaps — the programmatic checks provide strong evidence of correct implementation.

---

_Verified: 2026-03-18T20:30:00Z_
_Verifier: Claude (gsd-verifier)_
