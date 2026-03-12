<script lang="ts">
  import type { SearchResult } from '$lib/types.js';
  import ResultCard from './ResultCard.svelte';

  let { results }: { results: SearchResult[] } = $props();
</script>

<div class="flex flex-col gap-3 overflow-y-auto">
  {#if results.length === 0}
    <p class="text-slate-500 text-sm text-center py-8">No results</p>
  {/if}

  {#each results as result (result.file_path)}
    <ResultCard {result} />
  {/each}
</div>
