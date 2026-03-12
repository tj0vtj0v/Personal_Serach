---
phase: 13-text-search-query-pipeline-frontend-wiring
plan: "07"
subsystem: frontend-ui, backend-api
tags: [directory-manager, sources, admin, svelte, tdd]
dependency_graph:
  requires: [13-03, 13-04]
  provides: [UI-04, UI-05]
  affects: [frontend/src/routes/directories, frontend/src/lib/api.ts, backend/app/routers/admin.py]
tech_stack:
  added: []
  patterns: [SvelteKit route, Svelte 5 runes ($state), setInterval polling, TDD red-green]
key_files:
  created:
    - frontend/src/routes/directories/+page.svelte
  modified:
    - frontend/src/lib/api.ts
    - frontend/src/routes/+layout.svelte
    - backend/app/routers/admin.py
    - frontend/src/tests/DirectoryManager.test.ts
decisions:
  - "Nav bar replaces fixed logout div — logout button moved into nav aligned right, keeping authenticated-only guard"
  - "addSource default parameter source_type='local' matches backend CreateSourceRequest default"
  - "pollInterval uses setInterval in onMount / clearInterval in onDestroy — safe for SSR since SvelteKit only runs onMount in the browser"
metrics:
  duration_minutes: 21
  completed_date: "2026-03-12"
  tasks_completed: 3
  files_changed: 5
---

# Phase 13 Plan 07: Directory Manager Page Summary

**One-liner:** SvelteKit `/directories` route with add/remove/index controls wired to admin API, plus DELETE backend endpoint and nav bar.

## What Was Built

### Task 0 — DELETE /api/admin/sources/{source_id} backend endpoint (commit: 56b2c8f)
Added the missing `delete_source` handler to `backend/app/routers/admin.py` after the existing `patch_source` handler. Returns 204 on success and 404 when the source is not found. All 11 existing admin router tests continue to pass.

### Task 1 — Directory Manager page (RED: 9e41fcb, GREEN: 134ca7e)
TDD execution:
- RED: replaced 2 skipped Wave 0 stubs with 4 real tests (UI-04a, UI-04b, UI-04c, UI-05) — tests failed as expected because the component didn't exist.
- GREEN: added `addSource()` and `deleteSource()` to `frontend/src/lib/api.ts`, then created `frontend/src/routes/directories/+page.svelte` with:
  - Source list rendered from `getSources()` on mount
  - Add Source form with path input and type select, calls `addSource()`, appends to list
  - Remove button per row calls `deleteSource(source.id)`, filters from list
  - Index Now button per row calls `triggerIndex(source.id)`
  - Status polling every 2s via `getIndexStatus()` with `setInterval`/`clearInterval`
  - Result: 4/4 DirectoryManager tests pass, 0 skipped

### Task 2 — Navigation link to /directories (commit: 38e8f12)
Updated `+layout.svelte` to replace the fixed top-right logout button with a full nav bar containing Search (/), Directories (/directories) links and a right-aligned Logout button. Nav is only rendered when `data.user` is truthy (authenticated users only).

## Verification

- DirectoryManager tests: 4 passed, 0 skipped
- Full frontend vitest suite: 28 passed, 7 test files, 0 failures
- Backend admin router tests: 11 passed, 0 failures
- No stub references introduced by this plan's files

## Deviations from Plan

### Layout nav deviation (non-rule deviation — improved design)
The plan suggested adding a separate `<nav>` above `<slot />` unconditionally. The existing layout had an authenticated-only `{#if data.user}` block with a floating logout div. Rather than adding a second nav (which would duplicate when logged in and show nav when logged out), the logout button was merged into the new nav bar under the same `data.user` guard. This preserves the existing auth behavior while satisfying the nav link requirement.

## Self-Check: PASSED

Files exist:
- frontend/src/routes/directories/+page.svelte: FOUND
- frontend/src/lib/api.ts (addSource, deleteSource): FOUND
- frontend/src/routes/+layout.svelte (nav link): FOUND
- backend/app/routers/admin.py (delete_source): FOUND

Commits:
- 56b2c8f: feat(13-07): add DELETE /api/admin/sources/{source_id} backend endpoint
- 9e41fcb: test(13-07): add failing DirectoryManager tests for UI-04 and UI-05
- 134ca7e: feat(13-07): build Directory Manager page with add/remove/index (UI-04, UI-05)
- 38e8f12: feat(13-07): add navigation bar with Search and Directories links to layout
