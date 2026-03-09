# Phase 7: Web UI Shell - Research

**Researched:** 2026-03-09
**Domain:** SvelteKit 2 / Svelte 5 frontend UI components
**Confidence:** HIGH

## Summary

Phase 7 builds the complete search UI shell in the existing SvelteKit frontend using stub/mock data only — no real API calls. The project already has a running SvelteKit app (Svelte 5, TailwindCSS v4, adapter-node) with a single blank page. This phase replaces that blank page with the full search interface: search bar, results panel, filter sidebar, inline image thumbnails, streaming answer display, clipboard copy, and a dual-panel answer layout.

All interactivity is driven by in-memory stub data and client-side $state/$derived logic. The SSE streaming simulation uses `setInterval` to drip text into the answer area — no real EventSource connection is needed. Svelte 5 runes (`$state`, `$derived`, `$effect`) are the only reactivity primitives; Svelte 4 patterns are banned in this project.

**Primary recommendation:** Build all UI in `frontend/src/` using Svelte 5 runes only. Decompose into focused `.svelte` components in `src/lib/components/`. No new npm packages are required except Vitest + @testing-library/svelte for the test infrastructure Wave 0.

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| UI-01 | SvelteKit web UI with search bar, results panel, and answer display area | Svelte 5 runes layout patterns; $state for query/results; TailwindCSS v4 flex/grid utilities |
| UI-02 | Filter controls for folder path, file type, and date range | $state for active filters; $derived for filtered result set; HTML select/input bound with bind:value |
| UI-03 | Inline image thumbnail previews in search results | Native `<img loading="lazy">` with object-fit; stub image URLs; fallback on error |
| UI-04 | Streaming LLM response display via SSE (simulated) | $state string accumulator; $effect with setInterval drip; clearInterval on completion/unmount |
| UI-05 | Source file paths displayed with every result (copyable) | navigator.clipboard.writeText(); $state for copied feedback; no library needed |
| UI-06 | Dual-perspective answer display — two LLM responses side by side | CSS grid two-column; two independent streaming $state instances; identical drip mechanism |
</phase_requirements>

---

## Standard Stack

### Core (already installed — no new packages)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| svelte | ^5.53.7 | UI component framework with runes reactivity | Project choice (Phase 1 decision) |
| @sveltejs/kit | ^2.53.4 | File-based routing, SSR hooks, server proxy | Project choice (Phase 1 decision) |
| tailwindcss | ^4.0.0 | Utility CSS — no config file, single `@import` | Project choice (Phase 1 decision) |
| @tailwindcss/vite | ^4.0.0 | Vite plugin for TailwindCSS v4 | Project choice (Phase 1 decision) |
| typescript | ^5.0.0 | Type safety | Project standard |

### New Packages Required (test infrastructure only)

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| vitest | ^3.x | Unit/component test runner | Wave 0 — needed for Validation Architecture |
| @testing-library/svelte | ^5.x | Component mount/render/query utilities | Wave 0 — component integration tests |
| @testing-library/jest-dom | ^6.x | Extended DOM matchers (toBeInTheDocument etc.) | Wave 0 — assertion helpers |
| jsdom | ^25.x | DOM environment for vitest | Wave 0 — vitest env |

> NOTE: @testing-library/svelte v5 supports Svelte 5 runes. Earlier versions do not. Verify at install time.

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| @testing-library/svelte + jsdom | vitest-browser-svelte + Playwright | Browser mode is more accurate but has slower CI setup; jsdom is sufficient for this stub-only UI phase |
| native clipboard API | svelte-copy library | Library adds dependency for what is 3 lines of code; hand-roll is correct here |
| native `<img loading="lazy">` | svelte-img / zerodevx/svelte-img | Build-time image optimization is overkill for stub thumbnails using hardcoded URLs |

**Installation (Wave 0 test infrastructure):**
```bash
cd frontend
npm install -D vitest @testing-library/svelte @testing-library/jest-dom jsdom
```

---

## Architecture Patterns

### Recommended Project Structure

```
frontend/src/
├── routes/
│   └── +page.svelte          # Root search page — assembles all components
├── lib/
│   └── components/
│       ├── SearchBar.svelte          # Search input + submit button
│       ├── FilterPanel.svelte        # Folder/type/date filter controls
│       ├── ResultsList.svelte        # Scrollable list of ResultCard items
│       ├── ResultCard.svelte         # Single file result with path + thumbnail
│       ├── AnswerPanel.svelte        # Single streaming answer display
│       └── DualAnswerLayout.svelte   # Two AnswerPanel side-by-side
├── lib/
│   └── stub-data.ts                  # All stub data constants (exported)
├── app.css                           # @import "tailwindcss"; (unchanged)
└── app.html                          # (unchanged)

frontend/src/tests/
├── SearchBar.test.ts
├── FilterPanel.test.ts
├── ResultCard.test.ts
└── AnswerPanel.test.ts
```

### Pattern 1: $state + $derived for Filter Logic

**What:** Root page holds all state; $derived computes the filtered view.
**When to use:** Any time display data depends on filter inputs.

```svelte
<!-- +page.svelte -->
<script lang="ts">
  import { STUB_RESULTS } from '$lib/stub-data.js';
  import type { SearchResult } from '$lib/stub-data.js';

  let query = $state('');
  let filterFolder = $state('');
  let filterType = $state('');
  let filterDateFrom = $state('');
  let filterDateTo = $state('');

  let filteredResults = $derived.by(() => {
    return STUB_RESULTS.filter((r: SearchResult) => {
      if (filterFolder && !r.path.startsWith(filterFolder)) return false;
      if (filterType && r.fileType !== filterType) return false;
      if (filterDateFrom && r.modifiedDate < filterDateFrom) return false;
      if (filterDateTo && r.modifiedDate > filterDateTo) return false;
      return true;
    });
  });
</script>
```

Source: https://svelte.dev/docs/svelte/$derived

### Pattern 2: SSE Streaming Simulation with $effect + setInterval

**What:** Simulate token-by-token delivery by dripping characters from a stub string into a $state accumulator.
**When to use:** UI-04 and UI-06 streaming answer panels.

```svelte
<!-- AnswerPanel.svelte -->
<script lang="ts">
  let { stubText, autoStart = true }: { stubText: string; autoStart?: boolean } = $props();

  let displayed = $state('');
  let streaming = $state(false);
  let charIndex = $state(0);

  $effect(() => {
    if (!autoStart) return;
    streaming = true;
    const interval = setInterval(() => {
      if (charIndex >= stubText.length) {
        streaming = false;
        clearInterval(interval);
        return;
      }
      displayed += stubText[charIndex];
      charIndex += 1;
    }, 20);
    return () => clearInterval(interval);  // cleanup on unmount
  });
</script>

<div class="prose max-w-none">
  {displayed}{#if streaming}<span class="animate-pulse">|</span>{/if}
</div>
```

Source: https://svelte.dev/docs/svelte/$effect

**Key pitfall:** `$effect` does NOT track state read inside `setInterval` callbacks. Capture `charIndex` and `stubText` as local variables synchronously *before* the async boundary if needed. In this pattern, reading `charIndex` directly inside the interval callback is safe because the assignment `charIndex += 1` is a synchronous mutation of the outer $state variable.

### Pattern 3: Clipboard Copy with Visual Feedback

**What:** Copy a file path to clipboard; show a brief "Copied!" confirmation.
**When to use:** UI-05 copyable source paths.

```svelte
<!-- ResultCard.svelte (relevant snippet) -->
<script lang="ts">
  let { path }: { path: string } = $props();
  let copied = $state(false);

  async function copyPath() {
    await navigator.clipboard.writeText(path);
    copied = true;
    setTimeout(() => { copied = false; }, 1500);
  }
</script>

<button onclick={copyPath} class="text-xs text-slate-400 hover:text-slate-200">
  {copied ? 'Copied!' : path}
</button>
```

Source: https://jovianmoon.io/posts/copy-to-clipboard-in-svelte

### Pattern 4: Dual-Panel Layout (UI-06)

**What:** Two side-by-side `AnswerPanel` instances with different stub texts.
**When to use:** The dual-perspective answer area.

```svelte
<!-- DualAnswerLayout.svelte -->
<script lang="ts">
  import AnswerPanel from './AnswerPanel.svelte';
  import { STUB_ANSWER_A, STUB_ANSWER_B } from '$lib/stub-data.js';
</script>

<div class="grid grid-cols-2 gap-4">
  <div class="bg-slate-800 rounded-lg p-4">
    <h3 class="text-sm font-semibold text-slate-400 mb-2">Perspective A</h3>
    <AnswerPanel stubText={STUB_ANSWER_A} />
  </div>
  <div class="bg-slate-800 rounded-lg p-4">
    <h3 class="text-sm font-semibold text-slate-400 mb-2">Perspective B</h3>
    <AnswerPanel stubText={STUB_ANSWER_B} />
  </div>
</div>
```

### Pattern 5: Image Thumbnails with Error Fallback

**What:** Inline thumbnail using native `loading="lazy"` with onerror fallback.
**When to use:** UI-03 image thumbnail previews in ResultCard.

```svelte
<!-- ResultCard.svelte (relevant snippet) -->
<script lang="ts">
  let { result } = $props();
  let imgError = $state(false);
</script>

{#if result.thumbnailUrl && !imgError}
  <img
    src={result.thumbnailUrl}
    alt={result.filename}
    loading="lazy"
    class="w-16 h-16 object-cover rounded flex-shrink-0"
    onerror={() => { imgError = true; }}
  />
{/if}
```

### Anti-Patterns to Avoid

- **Svelte 4 reactive declarations (`$:`):** Banned in this project. Use `$derived` instead.
- **`export let` for props:** Banned. Use `$props()` rune.
- **`on:click` event directive syntax:** Svelte 5 uses `onclick={handler}` (DOM event attributes, not directives). The `on:` syntax still works but is deprecated.
- **Putting filter logic in $effect:** Filter derived data belongs in `$derived`, not `$effect`. Effects are for side effects, not computations.
- **Updating $state inside $derived:** Will throw. $derived must be pure.
- **TailwindCSS config file (tailwind.config.js):** v4 does not use this. Configuration goes in CSS via `@theme`, `@custom-variant` etc.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Filter computed state | Custom event bus or store | `$derived.by()` | Built-in, memoized, zero overhead |
| Streaming text animation | Web Worker / requestAnimationFrame | `setInterval` inside `$effect` with cleanup | 20ms intervals for character drip is sufficient; $effect handles lifecycle |
| Clipboard | Custom execCommand fallback | `navigator.clipboard.writeText()` | execCommand is deprecated; clipboard API works in all modern browsers |
| Component test runner | Custom DOM harness | Vitest + @testing-library/svelte | Standard SvelteKit test stack per official docs |

**Key insight:** Svelte 5's fine-grained reactivity means most "state management" problems are solved inline with $state/$derived — no external store library needed for this phase.

---

## Common Pitfalls

### Pitfall 1: $effect Tracking Broken by Async Boundary

**What goes wrong:** State read inside a `setTimeout` or `setInterval` callback is not tracked by `$effect`.
**Why it happens:** `$effect` only tracks synchronous reads during its setup phase.
**How to avoid:** Read all reactive dependencies synchronously at the top of the `$effect` body, then capture in local variables for use inside async callbacks.
**Warning signs:** Interval doesn't update when state changes; effect doesn't re-run as expected.

### Pitfall 2: $effect Returns Don't Suppress in Strict Mode

**What goes wrong:** Returning a non-function from `$effect` throws in development.
**Why it happens:** Svelte 5 enforces that `$effect` return values are teardown functions or `undefined`.
**How to avoid:** Only return cleanup functions (`() => clearInterval(...)`) or nothing.

### Pitfall 3: Svelte 5 `on:` Event Syntax vs. DOM Attribute Syntax

**What goes wrong:** Using `on:click` compiles with a deprecation warning; type errors in strict TypeScript mode.
**Why it happens:** Svelte 5 moved from directive syntax to DOM attribute syntax for events.
**How to avoid:** Use `onclick={handler}` not `on:click={handler}`. Both compile, but `onclick` is the Svelte 5 idiom used elsewhere in this codebase (per Phase 1 decision).
**Warning signs:** `svelte-check` warnings about deprecated event syntax.

### Pitfall 4: TailwindCSS v4 — No `darkMode` Config Key

**What goes wrong:** Adding `darkMode: 'class'` to a nonexistent `tailwind.config.js` has no effect.
**Why it happens:** TailwindCSS v4 removed the config file entirely.
**How to avoid:** Add dark mode variant in `app.css` using `@custom-variant dark (&:is(.dark *));` if dark mode is needed. For this phase, a dark background with hardcoded dark classes is simplest.

### Pitfall 5: `@testing-library/svelte` Version Must Be v5+

**What goes wrong:** @testing-library/svelte v4 does not support Svelte 5 runes; `render()` fails or produces misleading errors.
**Why it happens:** The library needed updates to work with Svelte 5's `mount` API.
**How to avoid:** Install `@testing-library/svelte@^5` explicitly.

### Pitfall 6: Vitest jsdom + Svelte 5 SSR Transform Issue

**What goes wrong:** Component tests throw `lifecycle_function_unavailable` when `.svelte` files are transformed to SSR mode under jsdom.
**Why it happens:** Vitest may apply SSR transforms to `.svelte` files in some configurations.
**How to avoid:** Add `resolve.conditions: ['browser']` (or use the `@testing-library/svelte/vite` plugin) in `vite.config.ts` test config to force browser transforms.

---

## Code Examples

Verified patterns from official sources:

### Stub Data Module (`src/lib/stub-data.ts`)

```typescript
// Source: project pattern — no external lib needed

export interface SearchResult {
  id: string;
  filename: string;
  path: string;
  fileType: string;           // 'image' | 'document' | 'code' | 'other'
  modifiedDate: string;       // ISO date string YYYY-MM-DD
  snippet: string;
  thumbnailUrl: string | null;
  score: number;
}

export const STUB_RESULTS: SearchResult[] = [
  {
    id: '1',
    filename: 'vacation-photo.jpg',
    path: 'D:/Photos/2024/vacation-photo.jpg',
    fileType: 'image',
    modifiedDate: '2024-07-15',
    snippet: 'Family vacation at the beach, sunset panorama.',
    thumbnailUrl: 'https://picsum.photos/seed/1/64/64',
    score: 0.97,
  },
  {
    id: '2',
    filename: 'project-notes.md',
    path: 'D:/Documents/work/project-notes.md',
    fileType: 'document',
    modifiedDate: '2025-11-03',
    snippet: 'Project kickoff notes: goals, stakeholders, timeline...',
    thumbnailUrl: null,
    score: 0.91,
  },
  {
    id: '3',
    filename: 'config.py',
    path: 'D:/Code/myproject/config.py',
    fileType: 'code',
    modifiedDate: '2026-01-20',
    snippet: 'DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///data.db")',
    thumbnailUrl: null,
    score: 0.85,
  },
];

export const STUB_ANSWER_A = `Based on your search, the most relevant files are vacation photos from 2024 and project notes from November. The beach photo matches visual similarity to your query. The project notes contain keyword matches in the first paragraph.`;

export const STUB_ANSWER_B = `From a chronological perspective, the most recently modified matching file is config.py (January 2026), followed by project-notes.md (November 2025). Older results include vacation photos from mid-2024. Consider filtering by date range to narrow results.`;
```

### Vitest Configuration for SvelteKit (Wave 0 addition to vite.config.ts)

```typescript
// frontend/vite.config.ts — updated for test support
// Source: https://svelte.dev/docs/svelte/testing

import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vitest/config';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  plugins: [tailwindcss(), sveltekit()],
  server: {
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      }
    }
  },
  test: {
    include: ['src/**/*.{test,spec}.{js,ts}'],
    environment: 'jsdom',
    setupFiles: ['./vitest-setup.ts'],
    globals: true,
  },
  resolve: {
    conditions: ['browser'],
  },
});
```

```typescript
// frontend/vitest-setup.ts
import '@testing-library/jest-dom/vitest';
```

### Component Test Example

```typescript
// frontend/src/tests/SearchBar.test.ts
// Source: https://svelte.dev/docs/svelte/testing

import { render, screen, fireEvent } from '@testing-library/svelte';
import { describe, it, expect } from 'vitest';
import SearchBar from '$lib/components/SearchBar.svelte';

describe('SearchBar', () => {
  it('renders search input', () => {
    render(SearchBar);
    expect(screen.getByRole('searchbox')).toBeInTheDocument();
  });

  it('emits query on form submit', async () => {
    const { component } = render(SearchBar);
    const input = screen.getByRole('searchbox');
    await fireEvent.input(input, { target: { value: 'beach photos' } });
    await fireEvent.submit(input.closest('form')!);
    // Verify via callback prop or event
  });
});
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `export let prop` for component props | `$props()` rune | Svelte 5 (Oct 2024) | Required by this project — all prior examples broken |
| `$:` reactive labels | `$derived` / `$effect` | Svelte 5 (Oct 2024) | Required by this project |
| `on:click` event directives | `onclick={...}` DOM attribute | Svelte 5 (Oct 2024) | `on:` still compiles but deprecated |
| `<slot>` for component composition | `{#snippet}` + `{@render}` | Svelte 5 (Oct 2024) | Slots still work; snippets preferred for new code |
| tailwind.config.js | No config file — CSS-only | TailwindCSS v4 (Jan 2025) | Single `@import "tailwindcss"` in app.css |
| `@apply` in component styles | Utility classes inline | TailwindCSS v4 best practice | `@apply` still works but unnecessary with v4 |

**Deprecated/outdated:**
- Svelte stores (`writable`, `readable`): Still available but `$state` in `.svelte.ts` files replaces them for most use cases
- `svelte/store` subscriptions (`$store` prefix): Not needed — use runes in `.svelte.ts` modules for shared state

---

## Open Questions

1. **Component test depth**
   - What we know: Official Svelte docs recommend Vitest + @testing-library/svelte for component tests
   - What's unclear: Whether the phase should test every component or just the non-trivial ones (streaming, filter, clipboard)
   - Recommendation: Focus tests on AnswerPanel (streaming timer), FilterPanel ($derived filter logic), and clipboard copy (async navigator API mock)

2. **Streaming start trigger**
   - What we know: autoStart=true in AnswerPanel will begin dripping on mount
   - What's unclear: Whether streaming should start on search submission or on mount
   - Recommendation: Tie streaming start to a prop like `active: boolean` that the parent sets when the "search" is "submitted"

3. **Responsive layout for dual panels**
   - What we know: `grid-cols-2` works on wide screens
   - What's unclear: Whether mobile is in scope (REQUIREMENTS.md says "Responsive web UI works on mobile browsers")
   - Recommendation: Use `grid-cols-1 md:grid-cols-2` — mobile stacks, desktop side-by-side

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | Vitest 3.x |
| Config file | `frontend/vite.config.ts` (test section — Wave 0 addition) |
| Setup file | `frontend/vitest-setup.ts` (Wave 0 creation) |
| Quick run command | `cd frontend && npx vitest run --reporter=dot` |
| Full suite command | `cd frontend && npx vitest run` |

### Phase Requirements to Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| UI-01 | Search bar renders, results panel renders with stub items, answer area renders | unit/component | `npx vitest run src/tests/SearchBar.test.ts` | Wave 0 |
| UI-02 | Filter by folder/type/date narrows displayed results | unit/component | `npx vitest run src/tests/FilterPanel.test.ts` | Wave 0 |
| UI-03 | ResultCard renders `<img>` when thumbnailUrl present; hides on error | unit/component | `npx vitest run src/tests/ResultCard.test.ts` | Wave 0 |
| UI-04 | AnswerPanel text accumulates over time; cursor shown while streaming | unit/component | `npx vitest run src/tests/AnswerPanel.test.ts` | Wave 0 |
| UI-05 | Clicking copy button calls clipboard.writeText with correct path | unit/component | `npx vitest run src/tests/ResultCard.test.ts` | Wave 0 |
| UI-06 | DualAnswerLayout renders two panels with independent content | unit/component | `npx vitest run src/tests/DualAnswerLayout.test.ts` | Wave 0 |

### Sampling Rate

- **Per task commit:** `cd frontend && npx vitest run --reporter=dot`
- **Per wave merge:** `cd frontend && npx vitest run`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `frontend/vite.config.ts` — add `test` block (vitest config, jsdom environment)
- [ ] `frontend/vitest-setup.ts` — `import '@testing-library/jest-dom/vitest'`
- [ ] `frontend/src/tests/SearchBar.test.ts` — covers UI-01
- [ ] `frontend/src/tests/FilterPanel.test.ts` — covers UI-02
- [ ] `frontend/src/tests/ResultCard.test.ts` — covers UI-03, UI-05
- [ ] `frontend/src/tests/AnswerPanel.test.ts` — covers UI-04
- [ ] `frontend/src/tests/DualAnswerLayout.test.ts` — covers UI-06
- [ ] Framework install: `cd frontend && npm install -D vitest @testing-library/svelte @testing-library/jest-dom jsdom`

---

## Sources

### Primary (HIGH confidence)
- https://svelte.dev/docs/svelte/$state — $state rune syntax and deep proxy behavior
- https://svelte.dev/docs/svelte/$derived — $derived rune and $derived.by pattern
- https://svelte.dev/docs/svelte/$effect — $effect rune, cleanup returns, async tracking caveat
- https://svelte.dev/docs/svelte/each — {#each} block syntax including keys and destructuring
- https://svelte.dev/docs/svelte/snippet — {#snippet} and {@render} syntax
- https://svelte.dev/docs/svelte/testing — Vitest + @testing-library/svelte setup
- https://tailwindcss.com/blog/tailwindcss-v4 — v4 changes (no config file, CSS-only setup)

### Secondary (MEDIUM confidence)
- https://jovianmoon.io/posts/copy-to-clipboard-in-svelte — clipboard copy pattern (verified against MDN clipboard API)
- https://mainmatter.com/blog/2025/03/11/global-state-in-svelte-5/ — Svelte 5 global state patterns (March 2025)

### Tertiary (LOW confidence)
- https://github.com/sveltejs/svelte/issues/11497 — `loading="lazy"` regression in Firefox (Svelte 5); may require explicit attribute ordering workaround

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all libraries are Phase 1 decisions already installed; versions verified from package.json
- Architecture: HIGH — Svelte 5 runes patterns confirmed via official docs
- Pitfalls: HIGH — $effect async tracking limitation confirmed in official $effect docs; Tailwind v4 config removal confirmed in official blog

**Research date:** 2026-03-09
**Valid until:** 2026-06-09 (stable ecosystem; Svelte and Tailwind rarely break within minor versions)
