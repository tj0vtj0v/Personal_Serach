---
phase: 07-web-ui-shell
plan: 01
subsystem: testing
tags: [vitest, svelte, testing-library, happy-dom, tdd, ui]

# Dependency graph
requires:
  - phase: 01-project-scaffolding
    provides: SvelteKit frontend with Vite, Tailwind v4, Svelte 5 runes

provides:
  - Vitest 4.x test infrastructure with happy-dom environment
  - SearchResult TypeScript interface in stub-data.ts
  - STUB_RESULTS, STUB_ANSWER_A, STUB_ANSWER_B constants
  - 5 RED test files covering UI-01 through UI-06
  - vitest-setup.ts with jest-dom matchers

affects:
  - 07-02 (component implementations make these RED tests GREEN)
  - 07-03 (main page wires components together)

# Tech tracking
tech-stack:
  added:
    - vitest@4.0.18
    - "@testing-library/svelte@^5"
    - "@testing-library/jest-dom"
    - happy-dom (replaces jsdom - ESM incompatibility workaround)
  patterns:
    - TDD RED phase: test files import non-existent components (fail at import)
    - stub-data.ts as single source of truth for UI types and test fixtures
    - $lib alias resolution via vite resolve.conditions browser

key-files:
  created:
    - frontend/vite.config.ts (updated with vitest test block)
    - frontend/vitest-setup.ts
    - frontend/src/lib/stub-data.ts
    - frontend/src/tests/SearchBar.test.ts
    - frontend/src/tests/FilterPanel.test.ts
    - frontend/src/tests/ResultCard.test.ts
    - frontend/src/tests/AnswerPanel.test.ts
    - frontend/src/tests/DualAnswerLayout.test.ts
  modified:
    - frontend/package.json (added vitest, testing-library, happy-dom)

key-decisions:
  - "happy-dom replaces jsdom: jsdom 27 pulled in @asamuzakjp/css-color and @csstools/css-calc (pure ESM) which vitest forks pool cannot require() in CommonJS worker — happy-dom has no such dependency"
  - "defineConfig imported from vitest/config (not vite) so test property is typed and recognized"
  - "resolve.conditions browser prevents SvelteKit SSR transforms from running during test execution in jsdom/happy-dom"

patterns-established:
  - "Test files use $lib/components/ path alias — components must live there for tests to pass"
  - "Stub data in src/lib/stub-data.ts imported with .js extension suffix for ESM compatibility"

requirements-completed: [UI-01, UI-02, UI-03, UI-04, UI-05, UI-06]

# Metrics
duration: 8min
completed: 2026-03-09
---

# Phase 7 Plan 01: Web UI Shell — Vitest Setup and RED Test Stubs Summary

**Vitest 4.x installed with happy-dom environment, SearchResult type and stub fixtures defined, and 5 RED test files covering all 6 UI requirements written**

## Performance

- **Duration:** 8 min
- **Started:** 2026-03-09T14:00:00Z
- **Completed:** 2026-03-09T14:08:00Z
- **Tasks:** 2
- **Files modified:** 9

## Accomplishments

- Vitest 4.0.18 installed with @testing-library/svelte v5, jest-dom, and happy-dom
- vite.config.ts updated to import from vitest/config with test block (jsdom→happy-dom environment, setupFiles, globals, browser resolve conditions)
- stub-data.ts created exporting SearchResult interface, STUB_RESULTS (3 items), STUB_ANSWER_A, STUB_ANSWER_B — single fixture source for all components
- 5 test files written in RED state covering UI-01 (SearchBar), UI-02 (FilterPanel), UI-03+UI-05 (ResultCard), UI-04 (AnswerPanel), UI-06 (DualAnswerLayout)
- All 5 test files collected by vitest; all fail with "Failed to resolve import" — correct RED state, no configuration errors

## Task Commits

Each task was committed atomically:

1. **Task 1: Install Vitest and configure test environment** - `075da46` (chore)
2. **Task 2: Create stub-data.ts and all RED test stubs** - `827d9c8` (test)

## Files Created/Modified

- `frontend/vite.config.ts` - Updated: import from vitest/config, added test block with happy-dom environment, resolve.conditions browser
- `frontend/vitest-setup.ts` - New: imports @testing-library/jest-dom/vitest for all test files
- `frontend/src/lib/stub-data.ts` - New: SearchResult interface, STUB_RESULTS (3 items), STUB_ANSWER_A, STUB_ANSWER_B
- `frontend/src/tests/SearchBar.test.ts` - New: RED tests for UI-01 (search input, submit button, onSearch callback)
- `frontend/src/tests/FilterPanel.test.ts` - New: RED tests for UI-02 (folder filter, file type select, date range, filter callback)
- `frontend/src/tests/ResultCard.test.ts` - New: RED tests for UI-03+UI-05 (filename/path display, thumbnail img, copy button, clipboard API)
- `frontend/src/tests/AnswerPanel.test.ts` - New: RED tests for UI-04 (answer container, inactive state, typewriter animation)
- `frontend/src/tests/DualAnswerLayout.test.ts` - New: RED tests for UI-06 (two answer panels, Perspective A/B headings)
- `frontend/package.json` - Updated: added vitest, @testing-library/svelte, @testing-library/jest-dom, happy-dom as devDependencies

## Decisions Made

- **happy-dom over jsdom:** jsdom 27.0.1 (latest) pulls in @asamuzakjp/css-color which requires @csstools/css-calc (pure ESM .mjs). Vitest's forks pool runs workers in CommonJS context and cannot require() ESM modules. happy-dom has no such CSS parsing dependency, making it compatible with the forks pool without needing `--experimental-vm-modules` or pool reconfiguration.
- **vitest/config import:** `defineConfig` must come from `vitest/config`, not `vite`, so the `test:` property is recognized and typed correctly.
- **resolve.conditions browser:** Prevents SvelteKit's SSR Vite transforms from processing .svelte files under the Node/jsdom environment, which would cause different behavior than the browser.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Switched from jsdom to happy-dom due to ESM incompatibility**
- **Found during:** Task 1 verification (install Vitest and configure test environment)
- **Issue:** jsdom 27.0.1 depends on @asamuzakjp/css-color which depends on @csstools/css-calc (pure ESM .mjs file). Vitest forks pool workers cannot require() ESM modules — error: `ERR_REQUIRE_ESM`. This blocked all 5 test files from running.
- **Fix:** Installed happy-dom; changed `environment: 'jsdom'` to `environment: 'happy-dom'` in vite.config.ts test block. Removed the `server.deps.inline` workaround that was also attempted but insufficient.
- **Files modified:** frontend/vite.config.ts, frontend/package.json
- **Verification:** `npx vitest run` collected all 5 test files and showed "5 failed" with "Failed to resolve import" errors (correct RED state) — no configuration errors
- **Committed in:** 827d9c8 (Task 2 commit)

---

**Total deviations:** 1 auto-fixed (Rule 3 - blocking)
**Impact on plan:** Required environment switch from jsdom to happy-dom. Both environments provide equivalent DOM simulation for component testing. No scope creep.

## Issues Encountered

- jsdom 27 ESM incompatibility with vitest forks pool — resolved by switching to happy-dom

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- Vitest infrastructure ready for Plan 02 (component implementation — GREEN phase)
- stub-data.ts provides the SearchResult type contract that all 5 components must satisfy
- All 5 test files are RED — Plan 02 implements components to make them GREEN
- Plan 03 wires components into the main page route

## Self-Check: PASSED

- frontend/vite.config.ts: FOUND
- frontend/vitest-setup.ts: FOUND
- frontend/src/lib/stub-data.ts: FOUND
- frontend/src/tests/SearchBar.test.ts: FOUND
- frontend/src/tests/FilterPanel.test.ts: FOUND
- frontend/src/tests/ResultCard.test.ts: FOUND
- frontend/src/tests/AnswerPanel.test.ts: FOUND
- frontend/src/tests/DualAnswerLayout.test.ts: FOUND
- Commit 075da46: FOUND
- Commit 827d9c8: FOUND

---
*Phase: 07-web-ui-shell*
*Completed: 2026-03-09*
