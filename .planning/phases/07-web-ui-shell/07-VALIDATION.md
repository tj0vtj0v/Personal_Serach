---
phase: 7
slug: web-ui-shell
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-09
---

# Phase 7 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | Vitest 3.x |
| **Config file** | `frontend/vite.config.ts` (test section — Wave 0 addition) |
| **Quick run command** | `cd frontend && npx vitest run --reporter=dot` |
| **Full suite command** | `cd frontend && npx vitest run` |
| **Estimated runtime** | ~10 seconds |

---

## Sampling Rate

- **After every task commit:** Run `cd frontend && npx vitest run --reporter=dot`
- **After every plan wave:** Run `cd frontend && npx vitest run`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** ~10 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 7-01-01 | 01 | 0 | UI-01, UI-02, UI-03, UI-04, UI-05, UI-06 | setup | `cd frontend && npm install -D vitest @testing-library/svelte @testing-library/jest-dom jsdom` | ❌ W0 | ⬜ pending |
| 7-01-02 | 01 | 0 | UI-01, UI-02, UI-03, UI-04, UI-05, UI-06 | setup | `cd frontend && npx vitest run --reporter=dot` | ❌ W0 | ⬜ pending |
| 7-02-01 | 02 | 1 | UI-01 | unit | `cd frontend && npx vitest run src/tests/SearchBar.test.ts` | ❌ W0 | ⬜ pending |
| 7-02-02 | 02 | 1 | UI-02 | unit | `cd frontend && npx vitest run src/tests/FilterPanel.test.ts` | ❌ W0 | ⬜ pending |
| 7-02-03 | 02 | 1 | UI-03, UI-05 | unit | `cd frontend && npx vitest run src/tests/ResultCard.test.ts` | ❌ W0 | ⬜ pending |
| 7-03-01 | 03 | 2 | UI-04 | unit | `cd frontend && npx vitest run src/tests/AnswerPanel.test.ts` | ❌ W0 | ⬜ pending |
| 7-03-02 | 03 | 2 | UI-06 | unit | `cd frontend && npx vitest run src/tests/DualAnswerLayout.test.ts` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `frontend/vite.config.ts` — add `test` block (vitest config, jsdom environment, browser resolve conditions)
- [ ] `frontend/vitest-setup.ts` — `import '@testing-library/jest-dom/vitest'`
- [ ] `frontend/src/tests/SearchBar.test.ts` — stubs for UI-01
- [ ] `frontend/src/tests/FilterPanel.test.ts` — stubs for UI-02
- [ ] `frontend/src/tests/ResultCard.test.ts` — stubs for UI-03 and UI-05
- [ ] `frontend/src/tests/AnswerPanel.test.ts` — stubs for UI-04
- [ ] `frontend/src/tests/DualAnswerLayout.test.ts` — stubs for UI-06
- [ ] Framework install: `cd frontend && npm install -D vitest @testing-library/svelte @testing-library/jest-dom jsdom`

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Streaming text animation visually renders smoothly | UI-04 | Visual timing check — jsdom timers are synchronous mocks | Open browser, submit search, observe character-by-character drip in answer area |
| Image thumbnails appear inline in results | UI-03 | External image URL loading can't be verified in jsdom | Open browser, check stub results display thumbnail images |
| Clipboard copy works in browser context | UI-05 | navigator.clipboard requires secure context (HTTPS or localhost) | Open browser, click copy button, paste in text editor to verify |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 15s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
