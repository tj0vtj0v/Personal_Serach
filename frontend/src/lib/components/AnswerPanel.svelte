<script lang="ts">
  import { streamAnswer } from '$lib/api.js';

  let { query, perspective }: { query: string; perspective: 'a' | 'b' } = $props();

  let displayed = $state('');
  let streaming = $state(false);

  $effect(() => {
    if (!query) { displayed = ''; streaming = false; return; }
    displayed = '';
    streaming = true;
    const es = streamAnswer(query, perspective);
    es.addEventListener('token', (e: MessageEvent) => { displayed += e.data; });
    es.addEventListener('done', () => { streaming = false; es.close(); });
    es.addEventListener('fallback', (e: MessageEvent) => { displayed = e.data || '[No local results]'; streaming = false; es.close(); });
    es.onerror = () => { streaming = false; es.close(); };
    return () => es.close();
  });
</script>

<div data-testid="answer-panel" class="prose prose-invert max-w-none min-h-[4rem]">
  {displayed}{#if streaming}<span class="animate-pulse">|</span>{/if}
</div>
