---
phase: 13-text-search-query-pipeline-frontend-wiring
plan: "05"
subsystem: frontend
tags: [svelte, sse, api-wiring, stub-removal]
dependency_graph:
  requires: ["13-03", "13-04"]
  provides: ["UI-01", "UI-02", "UI-03"]
  affects: ["+page.svelte", "AnswerPanel.svelte", "DualAnswerLayout.svelte"]
tech_stack:
  added: []
  patterns:
    - "EventSource in $effect with cleanup return — SSE lifecycle tied to Svelte reactivity"
    - "streamAnswer() abstraction hides EventSource construction from components"
    - "Empty array initial state — no stubs, no pre-populated results on load"
key_files:
  created: []
  modified:
    - frontend/src/lib/components/AnswerPanel.svelte
    - frontend/src/lib/components/DualAnswerLayout.svelte
    - frontend/src/routes/+page.svelte
    - frontend/src/tests/AnswerPanel.test.ts
    - frontend/src/tests/DualAnswerLayout.test.ts
decisions:
  - "AnswerPanel accepts {query, perspective} — query empty string means no stream opened, clean idle state"
  - "DualAnswerLayout accepts {query} and passes perspective='a'/'b' to its two AnswerPanel children"
  - "handleSearch wraps searchQuery() in try/catch — errors log to console and reset results to empty array"
  - "loading state shown as 'Searching...' text in header — minimal UI feedback without extra components"
  - "FilterPanel receives allResults (pre-filter) not displayedResults — preserves full facet set after filter"
metrics:
  duration_minutes: 196
  completed_date: "2026-03-12"
  tasks_completed: 2
  files_modified: 5
---

# Phase 13 Plan 05: Stub Removal and Real API Wiring Summary

Replaced all stub data with live API calls — AnswerPanel streams SSE tokens from /api/search/stream, DualAnswerLayout passes real query and perspective props, main page calls searchQuery() and tracks loading state.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Rewrite AnswerPanel and DualAnswerLayout for real SSE streaming | bee9c94 | AnswerPanel.svelte, DualAnswerLayout.svelte, AnswerPanel.test.ts, DualAnswerLayout.test.ts |
| 2 | Rewrite main search page to call real API | 4f5116b | +page.svelte |

## What Was Built

**AnswerPanel.svelte** — Completely rewritten. Dropped `stubText`/`active` props. Now accepts `{ query: string; perspective: 'a' | 'b' }`. Uses `streamAnswer()` from api.js inside a `$effect` block — opens EventSource when query changes, appends tokens on `token` events, stops on `done`/`fallback`/`onerror`, and closes the connection on cleanup. Shows blinking cursor while streaming.

**DualAnswerLayout.svelte** — Simplified to 13 lines. Removed STUB_ANSWER_A/B imports entirely. Accepts `{ query: string }` prop and fans out to two AnswerPanel instances with `perspective="a"` and `perspective="b"`.

**+page.svelte** — Removed STUB_RESULTS and stub-data imports. `handleSearch()` now `await`s `searchQuery()`, sets `allResults` and `displayedResults`, tracks `loading` state. `DualAnswerLayout` receives `query={currentQuery}` instead of `active={searching}`. FilterPanel still receives `allResults` (pre-filter) to preserve full facet set.

**Test files** — Both updated: AnswerPanel.test.ts mocks `$lib/api.js` and provides a MockEventSource class; DualAnswerLayout.test.ts mocks streamAnswer with a no-op object. New prop contracts verified.

## Verification

- No STUB_ or stub-data references in any of the three component files
- 6/6 Vitest tests pass (AnswerPanel: 4, DualAnswerLayout: 2)
- +page.svelte compiles without TypeScript errors
- EventSource cleanup handled in $effect return — no connection leaks on re-query

## Deviations from Plan

None - plan executed exactly as written.
