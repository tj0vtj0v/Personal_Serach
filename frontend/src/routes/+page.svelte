<script lang="ts">
  import SearchBar from '$lib/components/SearchBar.svelte';
  import FilterPanel from '$lib/components/FilterPanel.svelte';
  import ResultsList from '$lib/components/ResultsList.svelte';
  import DualAnswerLayout from '$lib/components/DualAnswerLayout.svelte';
  import { STUB_RESULTS, type SearchResult } from '$lib/stub-data.js';

  let searching = $state(false);
  let displayedResults = $state<SearchResult[]>(STUB_RESULTS);

  function handleSearch(_query: string) {
    // Reset streaming, then restart it
    searching = false;
    // Allow $effect to reset before restarting
    setTimeout(() => { searching = true; }, 0);
  }

  function handleFilter(filtered: SearchResult[]) {
    displayedResults = filtered;
  }
</script>

<main class="min-h-screen bg-slate-950 text-white flex flex-col">
  <!-- Header -->
  <header class="px-6 py-4 border-b border-slate-800">
    <h1 class="text-xl font-bold text-slate-200 mb-3">PersonalSearch</h1>
    <SearchBar onSearch={handleSearch} />
  </header>

  <!-- Main content: sidebar + results -->
  <div class="flex flex-1 overflow-hidden">
    <!-- Filter sidebar -->
    <aside class="w-64 shrink-0 border-r border-slate-800 p-4 overflow-y-auto">
      <FilterPanel results={STUB_RESULTS} onFilter={handleFilter} />
    </aside>

    <!-- Results + answers -->
    <div class="flex-1 overflow-y-auto p-4 flex flex-col gap-6">
      <!-- AI answer panels (above results) -->
      <section>
        <h2 class="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-3">AI Summary</h2>
        <DualAnswerLayout active={searching} />
      </section>

      <!-- Results list -->
      <section>
        <h2 class="text-sm font-semibold text-slate-400 uppercase tracking-wide mb-3">Results</h2>
        <ResultsList results={displayedResults} />
      </section>
    </div>
  </div>
</main>
