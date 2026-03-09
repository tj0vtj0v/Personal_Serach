<script lang="ts">
  let { onSearch }: { onSearch: (query: string) => void } = $props();

  let query = $state('');
</script>

<form
  role="search"
  class="flex gap-2 w-full"
  onsubmit={(e) => { e.preventDefault(); onSearch(query); }}
>
  <input
    type="search"
    bind:value={query}
    placeholder="Search files..."
    class="flex-1 px-4 py-2 rounded bg-slate-800 text-white border border-slate-700 focus:outline-none focus:border-blue-500"
  />
  <button
    type="submit"
    class="px-4 py-2 rounded bg-blue-600 text-white hover:bg-blue-700 font-medium"
  >
    Search
  </button>
</form>
