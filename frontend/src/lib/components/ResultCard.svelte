<script lang="ts">
  import type { SearchResult } from '$lib/types.js';
  import { openFolder } from '$lib/api.js';

  let { result }: { result: SearchResult } = $props();

  let copied = $state(false);
  let opening = $state(false);
  let imgError = $state(false);

  async function copyPath() {
    await navigator.clipboard.writeText(result.file_path);
    copied = true;
    setTimeout(() => { copied = false; }, 1500);
  }

  async function handleOpenFolder() {
    opening = true;
    try {
      await openFolder(result.file_path);
    } catch {
      // Explorer opened but returned non-zero (normal on some Windows versions)
    } finally {
      opening = false;
    }
  }
</script>

<div class="flex gap-4 p-4 bg-slate-800 rounded border border-slate-700 hover:border-slate-500">
  {#if result.thumbnailUrl && !imgError}
    <img src={result.thumbnailUrl} alt={result.filename} loading="lazy"
      class="w-16 h-16 object-cover rounded flex-shrink-0"
      onerror={() => { imgError = true; }} />
  {/if}

  <div class="flex flex-col gap-1 flex-1 min-w-0">
    <h3 class="text-white font-medium truncate">{result.filename}</h3>

    <div class="flex items-center gap-2">
      <span title={result.file_path}
        class="text-xs text-slate-500 truncate flex-1">{result.file_path}</span>
      <button onclick={copyPath} aria-label="Copy path"
        class="text-xs px-2 py-0.5 rounded bg-slate-700 text-slate-300 hover:bg-slate-600 hover:text-white flex-shrink-0">
        {copied ? 'Copied!' : 'Copy'}
      </button>
      <button onclick={handleOpenFolder} aria-label="Open folder" disabled={opening}
        class="text-xs px-2 py-0.5 rounded bg-slate-700 text-slate-300 hover:bg-slate-600 hover:text-white flex-shrink-0 disabled:opacity-50">
        {opening ? '...' : 'Open'}
      </button>
    </div>

    <p class="text-sm text-slate-400 line-clamp-2">{result.snippet}</p>
    <span class="text-xs text-slate-500">Score: {result.rerank_score.toFixed(3)}</span>
  </div>
</div>
