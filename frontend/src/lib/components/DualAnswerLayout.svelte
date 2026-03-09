<script lang="ts">
  import AnswerPanel from './AnswerPanel.svelte';
  import { STUB_ANSWER_A, STUB_ANSWER_B } from '$lib/stub-data.js';

  let { active }: { active: boolean } = $props();
</script>

<div class="grid grid-cols-1 md:grid-cols-2 gap-4">
  <div class="bg-slate-800 rounded-lg p-4">
    <h3 class="text-sm font-semibold text-slate-400 mb-2">Perspective A</h3>
    <AnswerPanel stubText={STUB_ANSWER_A} {active} />
  </div>
  <div class="bg-slate-800 rounded-lg p-4">
    <h3 class="text-sm font-semibold text-slate-400 mb-2">Perspective B</h3>
    <AnswerPanel stubText={STUB_ANSWER_B} {active} />
  </div>
</div>
