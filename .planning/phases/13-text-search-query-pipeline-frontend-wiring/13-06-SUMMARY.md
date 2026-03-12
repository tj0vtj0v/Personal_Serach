---
phase: 13-text-search-query-pipeline-frontend-wiring
plan: "06"
subsystem: frontend
tags: [svelte, api-integration, facets, file-explorer]
dependency_graph:
  requires: ["13-03", "13-04"]
  provides: ["UI-01", "UI-08", "UI-09"]
  affects: ["frontend/src/lib/components/FilterPanel.svelte", "frontend/src/lib/components/ResultCard.svelte"]
tech_stack:
  added: []
  patterns: ["onMount async fetch", "Svelte $derived.by for reactive filtering", "vi.mock module factory for API isolation"]
key_files:
  created: []
  modified:
    - frontend/src/lib/components/FilterPanel.svelte
    - frontend/src/lib/components/ResultCard.svelte
    - frontend/src/tests/FilterPanel.test.ts
    - frontend/src/tests/ResultCard.test.ts
decisions:
  - "FilterPanel filters by file_path prefix for source matching — avoids needing source_id in SearchResult"
  - "ResultCard file path displayed as <span> not <a href='file:///'> — browsers block file:// navigation"
  - "openFolder() errors silently swallowed — Windows Explorer often returns non-zero even on success"
metrics:
  duration_minutes: 20
  completed_date: "2026-03-12"
  tasks_completed: 2
  files_modified: 4
---

# Phase 13 Plan 06: FilterPanel + ResultCard API Wiring Summary

**One-liner:** FilterPanel wired to real /api/search/facets for source/mime dropdowns; ResultCard gains Open Folder button via openFolder() replacing blocked file:// href.

## What Was Built

### Task 1: FilterPanel rewrite with real facets API (commit: c621f61)

Replaced all stub-data imports with live API calls. FilterPanel now calls `getFacets()` on mount via `onMount`, populating:
- Source dropdown from `facets.sources` (SourceInfo[]) — filters by `file_path.startsWith(path)`
- Mime type dropdown from `facets.mime_types` (string[]) — filters by exact `mime_type` equality
- Date inputs retained (date-from, date-to) for future use

Client-side filtering uses `$derived.by()` reactive block; `$effect()` propagates filtered results to parent via `onFilter` callback. `getFacets()` failures are caught silently — filter UI degrades gracefully with empty dropdowns.

Test file updated: mocks `$lib/api.js` module with `vi.mock()`, uses inline `SearchResult` fixtures instead of STUB_RESULTS import.

### Task 2: ResultCard Open Folder button + fix file:// anti-pattern (commit: 96e1fea)

- Switched import from `$lib/stub-data.js` to `$lib/types.js` for `SearchResult`
- Added `openFolder` import from `$lib/api.js`
- Replaced `<a href="file:///{result.path}">` with `<span title={result.file_path}>` — browsers uniformly block file:// navigation
- Updated field references: `result.path` → `result.file_path`, `result.score` → `result.rerank_score`
- Added "Open" button with `aria-label="Open folder"` calling `handleOpenFolder()`, disabled while `opening` state is true
- Score display uses `.toFixed(3)` for consistent precision

Test file updated: mocks `$lib/api.js`, inline fixtures for both result with and without thumbnailUrl, added Open Folder button test.

## Verification Results

```
grep "stub-data" FilterPanel.svelte ResultCard.svelte → no output (exit 1 = no matches)

vitest run FilterPanel.test.ts ResultCard.test.ts
  13 passed (13)

vitest run (full suite)
  24 passed | 2 skipped (Wave 0 stubs, expected)
```

## Deviations from Plan

None — plan executed exactly as written.

## Self-Check: PASSED

- `frontend/src/lib/components/FilterPanel.svelte` — FOUND
- `frontend/src/lib/components/ResultCard.svelte` — FOUND
- `frontend/src/tests/FilterPanel.test.ts` — FOUND
- `frontend/src/tests/ResultCard.test.ts` — FOUND
- Commit c621f61 — FOUND
- Commit 96e1fea — FOUND
