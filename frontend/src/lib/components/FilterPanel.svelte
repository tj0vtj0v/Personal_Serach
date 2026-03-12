<script lang="ts">
  import { onMount } from 'svelte';
  import { getFacets } from '$lib/api.js';
  import type { SearchResult, SourceInfo } from '$lib/types.js';

  let {
    results,
    onFilter,
  }: {
    results: SearchResult[];
    onFilter: (r: SearchResult[]) => void;
  } = $props();

  let facetSources = $state<SourceInfo[]>([]);
  let facetMimeTypes = $state<string[]>([]);
  let filterSourcePath = $state('');
  let filterMimeType = $state('');
  let filterDateFrom = $state('');
  let filterDateTo = $state('');

  onMount(async () => {
    try {
      const facets = await getFacets();
      facetSources = facets.sources;
      facetMimeTypes = facets.mime_types;
    } catch {
      // facets unavailable — filters still work on in-memory results
    }
  });

  let filteredResults = $derived.by(() => {
    return results.filter((r) => {
      if (filterSourcePath && !r.file_path.startsWith(filterSourcePath)) return false;
      if (filterMimeType && r.mime_type !== filterMimeType) return false;
      // Date filtering uses file_path modification date — not available in SearchResult yet; skip for now
      return true;
    });
  });

  $effect(() => {
    onFilter(filteredResults);
  });
</script>

<div class="flex flex-col gap-3 p-4 bg-slate-800 rounded">
  <div class="flex flex-col gap-1">
    <label for="source-filter" class="text-sm text-slate-300">Source</label>
    <select
      id="source-filter"
      bind:value={filterSourcePath}
      class="px-3 py-1.5 rounded bg-slate-700 text-white border border-slate-600 focus:outline-none focus:border-blue-500 text-sm"
    >
      <option value="">All Sources</option>
      {#each facetSources as src}
        <option value={src.path}>{src.path}</option>
      {/each}
    </select>
  </div>

  <div class="flex flex-col gap-1">
    <label for="type-filter" class="text-sm text-slate-300">File Type</label>
    <select
      id="type-filter"
      bind:value={filterMimeType}
      class="px-3 py-1.5 rounded bg-slate-700 text-white border border-slate-600 focus:outline-none focus:border-blue-500 text-sm"
    >
      <option value="">All Types</option>
      {#each facetMimeTypes as mt}
        <option value={mt}>{mt}</option>
      {/each}
    </select>
  </div>

  <div class="flex flex-col gap-1">
    <label for="date-from" class="text-sm text-slate-300">From</label>
    <input id="date-from" type="date" bind:value={filterDateFrom}
      class="px-3 py-1.5 rounded bg-slate-700 text-white border border-slate-600 focus:outline-none focus:border-blue-500 text-sm" />
  </div>

  <div class="flex flex-col gap-1">
    <label for="date-to" class="text-sm text-slate-300">To</label>
    <input id="date-to" type="date" bind:value={filterDateTo}
      class="px-3 py-1.5 rounded bg-slate-700 text-white border border-slate-600 focus:outline-none focus:border-blue-500 text-sm" />
  </div>
</div>
