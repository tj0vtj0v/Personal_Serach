<script lang="ts">
  let { stubText, active }: { stubText: string; active: boolean } = $props();

  let displayed = $state('');
  let streaming = $state(false);
  let charIndex = $state(0);

  $effect(() => {
    // Read active synchronously so $effect re-runs when active changes
    if (!active) {
      displayed = '';
      charIndex = 0;
      streaming = false;
      return;
    }
    displayed = '';
    charIndex = 0;
    streaming = true;
    const interval = setInterval(() => {
      if (charIndex >= stubText.length) {
        streaming = false;
        clearInterval(interval);
        return;
      }
      displayed += stubText[charIndex];
      charIndex += 1;
    }, 20);
    return () => clearInterval(interval);
  });
</script>

<div data-testid="answer-panel" class="prose prose-invert max-w-none min-h-[4rem]">
  {displayed}{#if streaming}<span class="animate-pulse">|</span>{/if}
</div>
