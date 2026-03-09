<script lang="ts">
  import type { SearchResult } from '$lib/stub-data.js';

  let {
    results,
    onFilter,
  }: {
    results: SearchResult[];
    onFilter: (r: SearchResult[]) => void;
  } = $props();

  let filterFolder = $state('');
  let filterType = $state('');
  let filterDateFrom = $state('');
  let filterDateTo = $state('');

  let filteredResults = $derived.by(() => {
    return results.filter((r) => {
      if (filterFolder && !r.path.startsWith(filterFolder)) return false;
      if (filterType && r.fileType !== filterType) return false;
      if (filterDateFrom && r.modifiedDate < filterDateFrom) return false;
      if (filterDateTo && r.modifiedDate > filterDateTo) return false;
      return true;
    });
  });

  $effect(() => {
    onFilter(filteredResults);
  });
</script>

<div class="flex flex-col gap-3 p-4 bg-slate-800 rounded">
  <div class="flex flex-col gap-1">
    <label for="folder-filter" class="text-sm text-slate-300">Folder</label>
    <input
      id="folder-filter"
      type="text"
      bind:value={filterFolder}
      placeholder="Filter by folder path..."
      class="px-3 py-1.5 rounded bg-slate-700 text-white border border-slate-600 focus:outline-none focus:border-blue-500 text-sm"
    />
  </div>

  <div class="flex flex-col gap-1">
    <label for="type-filter" class="text-sm text-slate-300">File Type</label>
    <select
      id="type-filter"
      bind:value={filterType}
      class="px-3 py-1.5 rounded bg-slate-700 text-white border border-slate-600 focus:outline-none focus:border-blue-500 text-sm"
    >
      <option value="">All</option>
      <option value="image">Image</option>
      <option value="document">Document</option>
      <option value="code">Code</option>
      <option value="other">Other</option>
    </select>
  </div>

  <div class="flex gap-4">
    <div class="flex flex-col gap-1 flex-1">
      <label for="date-from" class="text-sm text-slate-300">From</label>
      <input
        id="date-from"
        type="date"
        bind:value={filterDateFrom}
        class="px-3 py-1.5 rounded bg-slate-700 text-white border border-slate-600 focus:outline-none focus:border-blue-500 text-sm"
      />
    </div>
    <div class="flex flex-col gap-1 flex-1">
      <label for="date-to" class="text-sm text-slate-300">To</label>
      <input
        id="date-to"
        type="date"
        bind:value={filterDateTo}
        class="px-3 py-1.5 rounded bg-slate-700 text-white border border-slate-600 focus:outline-none focus:border-blue-500 text-sm"
      />
    </div>
  </div>
</div>
