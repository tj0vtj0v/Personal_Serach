<script>
  import '../app.css';
  import { page } from '$app/stores';
  let { children, data } = $props();

  async function logout() {
    await fetch('/api/auth/logout', { method: 'POST' });
    window.location.href = '/login';
  }
</script>

{#if data.user}
  <nav class="bg-slate-900 border-b border-slate-800 px-6 py-2 flex gap-4 text-sm items-center">
    <a href="/" class="{$page.url.pathname === '/' ? 'text-white' : 'text-slate-400'} hover:text-white">Search</a>
    <a href="/directories" class="{$page.url.pathname.startsWith('/directories') ? 'text-white' : 'text-slate-400'} hover:text-white">Directories</a>
    <a href="/images" class="{$page.url.pathname.startsWith('/images') ? 'text-white' : 'text-slate-400'} hover:text-white">Images</a>
    <a href="/faces" class="{$page.url.pathname.startsWith('/faces') ? 'text-white' : 'text-slate-400'} hover:text-white">Faces</a>
    {#if data.user.is_admin}
      <a href="/admin" class="{$page.url.pathname.startsWith('/admin') ? 'text-white' : 'text-slate-400'} hover:text-white">Admin</a>
    {/if}
    <div class="ml-auto">
      <button onclick={logout} class="text-xs text-gray-400 hover:text-gray-600">Logout</button>
    </div>
  </nav>
{/if}

{@render children()}
