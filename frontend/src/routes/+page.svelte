<script lang="ts">
  import SearchBar from '$lib/components/SearchBar.svelte';
  import FilterPanel from '$lib/components/FilterPanel.svelte';
  import ResultsList from '$lib/components/ResultsList.svelte';
  import DualAnswerLayout from '$lib/components/DualAnswerLayout.svelte';
  import { searchQuery } from '$lib/api.js';
  import type { SearchResult } from '$lib/types.js';

  let loading = $state(false);
  let currentQuery = $state('');
  let allResults = $state<SearchResult[]>([]);
  let displayedResults = $state<SearchResult[]>([]);

  async function handleSearch(query: string) {
    loading = true;
    currentQuery = query;
    try {
      allResults = await searchQuery(query);
      displayedResults = allResults;
    } catch (err) {
      console.error('Search error:', err);
      allResults = [];
      displayedResults = [];
    } finally {
      loading = false;
    }
  }

  function handleFilter(filtered: SearchResult[]) {
    displayedResults = filtered;
  }
</script>

<main class="min-h-screen bg-slate-950 text-white flex flex-col">
  <header class="px-6 py-4 border-b border-slate-800">
    <h1 class="text-xl font-bold text-slate-200 mb-3">PersonalSearch</h1>
    <SearchBar onSearch={handleSearch} />
    {#if loading}<p class="text-xs text-slate-500 mt-1">Searching...</p>{/if}
  </header>

  <div class="flex flex-1 overflow-hidden">
    <aside class="w-64 shrink-0 border-r border-slate-800 p-4 overflow-y-auto">
      <FilterPanel results={allResults} onFilter={handleFilter} />
    </aside>

    <div class="flex-1 overflow-y-auto p-4 flex flex-col gap-6">
      <section>
        <h2 class="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-3">AI Summary</h2>
        <DualAnswerLayout query={currentQuery} />
      </section>

      <section>
        <h2 class="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-3">Results</h2>
        <ResultsList results={displayedResults} />
      </section>
    </div>
  </div>
</main>
