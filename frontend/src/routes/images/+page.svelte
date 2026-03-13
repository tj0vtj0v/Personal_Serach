<script lang="ts">
  import { imageSearch, imageSimilar } from '$lib/api.js';
  import type { ImageSearchResult } from '$lib/types.js';

  let query = '';
  let results: ImageSearchResult[] = [];
  let loading = false;
  let error = '';
  let uploadFile: File | null = null;
  let mode: 'text' | 'image' = 'text';

  async function handleTextSearch() {
    if (!query.trim()) return;
    loading = true;
    error = '';
    try {
      results = await imageSearch(query.trim());
    } catch (e) {
      error = e instanceof Error ? e.message : 'Search failed';
      results = [];
    } finally {
      loading = false;
    }
  }

  async function handleImageUpload() {
    if (!uploadFile) return;
    loading = true;
    error = '';
    try {
      results = await imageSimilar(uploadFile);
    } catch (e) {
      error = e instanceof Error ? e.message : 'Search failed';
      results = [];
    } finally {
      loading = false;
    }
  }

  function onFileChange(e: Event) {
    const input = e.target as HTMLInputElement;
    uploadFile = input.files?.[0] ?? null;
  }
</script>

<svelte:head>
  <title>Image Search — PersonalSearch</title>
</svelte:head>

<main class="max-w-5xl mx-auto px-4 py-8">
  <h1 class="text-2xl font-bold mb-6">Image Search</h1>

  <!-- Mode toggle -->
  <div class="flex gap-4 mb-6">
    <button
      class="px-4 py-2 rounded {mode === 'text' ? 'bg-blue-600 text-white' : 'bg-gray-200 text-gray-700'}"
      on:click={() => { mode = 'text'; results = []; error = ''; }}
    >
      Search by Text
    </button>
    <button
      class="px-4 py-2 rounded {mode === 'image' ? 'bg-blue-600 text-white' : 'bg-gray-200 text-gray-700'}"
      on:click={() => { mode = 'image'; results = []; error = ''; }}
    >
      Find Similar Images
    </button>
  </div>

  <!-- Text search -->
  {#if mode === 'text'}
    <form on:submit|preventDefault={handleTextSearch} class="flex gap-2 mb-6">
      <input
        type="text"
        bind:value={query}
        placeholder="Describe an image (e.g. sunset over mountains)"
        class="flex-1 border rounded px-3 py-2 text-sm"
      />
      <button
        type="submit"
        disabled={loading || !query.trim()}
        class="px-4 py-2 bg-blue-600 text-white rounded disabled:opacity-50"
      >
        {loading ? 'Searching…' : 'Search'}
      </button>
    </form>
  {/if}

  <!-- Image upload -->
  {#if mode === 'image'}
    <div class="mb-6">
      <label class="block text-sm font-medium mb-2">Upload a reference image</label>
      <input type="file" accept="image/*" on:change={onFileChange} class="mb-3" />
      <button
        on:click={handleImageUpload}
        disabled={loading || !uploadFile}
        class="px-4 py-2 bg-blue-600 text-white rounded disabled:opacity-50"
      >
        {loading ? 'Searching…' : 'Find Similar'}
      </button>
    </div>
  {/if}

  {#if error}
    <p class="text-red-600 text-sm mb-4">{error}</p>
  {/if}

  <!-- Results grid -->
  {#if results.length > 0}
    <p class="text-sm text-gray-500 mb-4">{results.length} result{results.length !== 1 ? 's' : ''}</p>
    <div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-4">
      {#each results as result (result.file_path + ':' + result.frame_index)}
        <div class="border rounded overflow-hidden shadow-sm hover:shadow-md transition-shadow">
          <img
            src={result.thumbnail_url}
            alt={result.file_path.split('/').pop() ?? 'image'}
            class="w-full h-40 object-cover bg-gray-100"
            loading="lazy"
          />
          <div class="p-2">
            <p class="text-xs text-gray-600 truncate" title={result.file_path}>
              {result.file_path.split(/[\\/]/).pop() ?? result.file_path}
            </p>
            {#if result.frame_time_sec !== null}
              <p class="text-xs text-gray-400">Frame @ {result.frame_time_sec.toFixed(1)}s</p>
            {/if}
            <p class="text-xs text-gray-400">Score: {result.score.toFixed(3)}</p>
          </div>
        </div>
      {/each}
    </div>
  {:else if !loading && (query || uploadFile)}
    <p class="text-gray-500 text-sm">No results found.</p>
  {/if}
</main>
