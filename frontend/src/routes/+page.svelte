<script lang="ts">
  let apiStatus = $state('');

  async function checkHealth() {
    const res = await fetch('/api/health');
    const data = await res.json();
    apiStatus = data.status;
  }
</script>

<main class="min-h-screen p-8">
  <h1 class="text-3xl font-bold mb-4">PersonalSearch</h1>
  <button
    class="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700"
    onclick={checkHealth}
  >
    Check API
  </button>
  {#if apiStatus}
    <p class="mt-4">API status: {apiStatus}</p>
  {/if}
</main>
