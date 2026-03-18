---
phase: 16-ssh-source-connector
plan: "03"
subsystem: api
tags: [ssh, credentials, admin-router, fastapi, svelte, frontend]

requires:
  - phase: 16-01
    provides: [ssh_creds._CREDS_FILE, load_ssh_creds, SSHSourceConnector]
provides:
  - POST /admin/sources/{id}/ssh-credentials endpoint (204 on success, 404 on unknown source)
  - SSHCredentialsRequest Pydantic model in admin router
  - storeSSHCredentials() TypeScript function in api.ts
  - SSH type option in directories page source-type dropdown
  - Configure SSH button for SSH sources in directories page
  - SSH credential modal (host/port/username/key_path/password) in directories page
affects: [16-ssh-source-connector]

tech-stack:
  added: []
  patterns:
    - "Admin endpoint monkeypatches _CREDS_FILE in tests via import app.routers.admin as admin_mod"
    - "TDD pattern: client_with_db fixture mirrors admin test fixture (in-memory SQLite, StaticPool, JWT override)"
    - "SSH credential modal uses sshTarget state variable as show/hide toggle — null = hidden"

key-files:
  created: []
  modified:
    - backend/app/routers/admin.py
    - backend/tests/indexer/test_router.py
    - frontend/src/routes/directories/+page.svelte
    - frontend/src/lib/api.ts

key-decisions:
  - "Tests placed in test_router.py (indexer package) per plan spec — client_with_db fixture added alongside existing client fixture"
  - "monkeypatch.setattr(admin_mod, '_CREDS_FILE', ...) used to redirect file writes to tmp_path in tests"
  - "SSH credential modal uses sshTarget = null as close mechanism — avoids separate boolean state"
  - "storeSSHCredentials runs from backend/ directory (not root) to avoid COMPOSE_FILE pydantic env var conflict"

patterns-established:
  - "Pattern: Admin endpoint for credential-like data: read existing JSON, merge by str(id) key, write back"
  - "Pattern: Frontend modal driven by nullable state variable (sshTarget: SourceInfo | null)"

requirements-completed:
  - SRCS-02

duration: 432min
completed: 2026-03-18
---

# Phase 16 Plan 03: SSH Credential Storage API + Frontend Configuration Summary

**POST /admin/sources/{id}/ssh-credentials endpoint and SSH credential modal in the directories page — completes the user-facing gap for SSH source setup without env vars.**

## Performance

- **Duration:** ~7 min (actual execution time)
- **Started:** 2026-03-18T19:47:37Z
- **Completed:** 2026-03-18T19:54:58Z
- **Tasks:** 2 (+ 1 TDD red commit)
- **Files modified:** 4

## Accomplishments

- `POST /admin/sources/{id}/ssh-credentials` endpoint reads/merges/writes `data/ssh_credentials.json`, returns 204, 404 on unknown source, 403 via require_admin dependency
- TDD: two tests (`test_store_ssh_credentials`, `test_ssh_credentials_source_not_found`) added with `client_with_db` fixture — both pass
- Frontend directories page has `ssh` in type dropdown, "Configure SSH" button on SSH sources, and credential modal (host/port/username/key_path/password) that calls `storeSSHCredentials()`
- Frontend builds cleanly with no TypeScript errors

## Task Commits

Each task was committed atomically:

1. **TDD RED: SSH endpoint tests** - `d6eb34a` (test)
2. **Task 1: POST /admin/sources/{id}/ssh-credentials** - `3c0f492` (feat)
3. **Task 2: Frontend SSH source type + credential form** - `bf3a1e1` (feat)

**Plan metadata:** (docs commit — see final_commit below)

_Note: TDD task has separate RED commit per protocol._

## Files Created/Modified

- `backend/app/routers/admin.py` — added `import json`, `from app.indexer.ssh_creds import _CREDS_FILE`, `SSHCredentialsRequest` model, `store_ssh_credentials` endpoint
- `backend/tests/indexer/test_router.py` — added `client_with_db` fixture, `test_store_ssh_credentials`, `test_ssh_credentials_source_not_found`
- `frontend/src/lib/api.ts` — added `SSHCredentials` interface and `storeSSHCredentials()` function
- `frontend/src/routes/directories/+page.svelte` — added `ssh` dropdown option, SSH state variables, `handleSSHSave()`, "Configure SSH" button, SSH credential modal

## Decisions Made

- Tests placed in `test_router.py` (indexer package) as specified in plan — `client_with_db` fixture added alongside the existing `client` fixture
- `monkeypatch.setattr(admin_mod, '_CREDS_FILE', tmp_path / "ssh_credentials.json")` used to redirect file writes to `tmp_path` — avoids touching real `data/` directory in tests
- SSH credential modal uses `sshTarget = null` as the close/hide mechanism, avoiding a separate boolean toggle
- Tests must be run from `backend/` directory (`uv run pytest`) not from root — root `.env` contains `COMPOSE_FILE=compose.yml` which causes a pydantic `extra_forbidden` validation error on `AuthSettings`

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered

- `test_manual_trigger` was already failing before this plan (Qdrant not running in dev environment). Pre-existing issue, out of scope.
- Tests must run from `backend/` directory due to root `.env` containing `COMPOSE_FILE` which pydantic rejects as extra field. This is a pre-existing env issue, not introduced here.

## User Setup Required

None — no external service configuration required. Admin can now configure SSH credentials via the UI without touching env vars.

## Next Phase Readiness

- SSH credential storage complete — `load_ssh_creds()` will now find credentials written by this endpoint
- IndexerService SSH dispatch (Phase 16-02) can now load credentials from `data/ssh_credentials.json` for any source registered as `source_type='ssh'`
- All three Phase 16 plans complete: connector infrastructure (01), service integration (02), credential API + UI (03)

---
*Phase: 16-ssh-source-connector*
*Completed: 2026-03-18*
