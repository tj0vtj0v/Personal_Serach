<script lang="ts">
  import AnswerPanel from './AnswerPanel.svelte';
  let { query }: { query: string } = $props();
</script>

<div class="grid grid-cols-1 md:grid-cols-2 gap-4">
  <div class="bg-slate-800 rounded-lg p-4">
    <h3 class="text-sm font-semibold text-slate-400 mb-2">AI Summary</h3>
    <AnswerPanel {query} perspective="a" />
  </div>
  <div class="bg-slate-800 rounded-lg p-4">
    <h3 class="text-sm font-semibold text-slate-400 mb-2">AI Summary (Alt)</h3>
    <AnswerPanel {query} perspective="b" />
  </div>
</div>
