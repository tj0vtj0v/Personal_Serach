<script>
  import '../app.css';
  let { children, data } = $props();

  async function logout() {
    await fetch('/api/auth/logout', { method: 'POST' });
    window.location.href = '/login';
  }
</script>

{#if data.user}
  <div class="fixed top-3 right-4 z-50">
    <button onclick={logout} class="text-xs text-gray-400 hover:text-gray-600">Logout</button>
  </div>
{/if}

{@render children()}
