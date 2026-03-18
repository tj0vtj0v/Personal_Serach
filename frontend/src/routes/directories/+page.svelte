<script lang="ts">
  import { onMount, onDestroy } from 'svelte';
  import { getSources, addSource, deleteSource, triggerIndex, getIndexStatus, storeSSHCredentials } from '$lib/api.js';
  import type { SourceInfo, IndexStatus } from '$lib/types.js';

  let sources = $state<SourceInfo[]>([]);
  let statusMap = $state<Record<number, IndexStatus>>({});
  let triggering = $state<Record<number, boolean>>({});
  let loadError = $state('');
  let addPath = $state('');
  let addType = $state('local');
  let addError = $state('');
  let adding = $state(false);
  let pollInterval: ReturnType<typeof setInterval> | null = null;

  let sshTarget = $state<SourceInfo | null>(null);
  let sshHost = $state('');
  let sshPort = $state(22);
  let sshUser = $state('');
  let sshKeyPath = $state('');
  let sshPassword = $state('');
  let sshError = $state('');
  let sshSaving = $state(false);

  onMount(async () => {
    try {
      sources = await getSources();
    } catch {
      loadError = 'Could not load sources. Are you signed in as admin?';
    }
    await refreshStatus();
    pollInterval = setInterval(refreshStatus, 2000);
  });

  onDestroy(() => {
    if (pollInterval) clearInterval(pollInterval);
  });

  async function refreshStatus() {
    try {
      const statuses = await getIndexStatus();
      const map: Record<number, IndexStatus> = {};
      for (const s of statuses) map[s.source_id] = s;
      statusMap = map;
    } catch {
      // ignore transient errors
    }
  }

  async function handleAdd() {
    if (!addPath.trim()) return;
    adding = true;
    addError = '';
    try {
      const created = await addSource(addPath.trim(), addType);
      sources = [...sources, created];
      addPath = '';
    } catch (err) {
      addError = err instanceof Error ? err.message : 'Failed to add source';
    } finally {
      adding = false;
    }
  }

  async function handleRemove(sourceId: number) {
    try {
      await deleteSource(sourceId);
      sources = sources.filter(s => s.id !== sourceId);
    } catch (err) {
      console.error('Remove failed:', err);
    }
  }

  async function handleTrigger(sourceId: number) {
    triggering = { ...triggering, [sourceId]: true };
    try {
      await triggerIndex(sourceId);
      await refreshStatus();
    } catch (err) {
      console.error('Trigger failed:', err);
    } finally {
      triggering = { ...triggering, [sourceId]: false };
    }
  }

  async function handleSSHSave() {
    if (!sshTarget) return;
    sshSaving = true;
    sshError = '';
    try {
      await storeSSHCredentials(sshTarget.id, {
        host: sshHost,
        port: sshPort,
        username: sshUser,
        key_path: sshKeyPath || null,
        password: sshPassword || null,
      });
      sshTarget = null;
    } catch (err) {
      sshError = err instanceof Error ? err.message : 'Failed to save credentials';
    } finally {
      sshSaving = false;
    }
  }

  function statusLabel(status: IndexStatus | undefined): string {
    if (!status) return 'Never run';
    if (status.status === 'running') return `Running... (${status.files_indexed} files)`;
    if (status.status === 'error') return `Error: ${status.errors[0] ?? 'unknown'}`;
    return `Idle — ${status.files_indexed} files indexed${status.last_run ? ` (last: ${new Date(status.last_run).toLocaleString()})` : ''}`;
  }
</script>

<main class="min-h-screen bg-slate-950 text-white p-6">
  <h1 class="text-xl font-bold text-slate-200 mb-6">Directory Manager</h1>

  <!-- Add Source form -->
  <form
    onsubmit={(e) => { e.preventDefault(); handleAdd(); }}
    class="flex gap-2 mb-6 items-end"
    data-testid="add-source-form"
  >
    <div class="flex flex-col gap-1">
      <label class="text-xs text-slate-400" for="add-path">Path</label>
      <input
        id="add-path"
        type="text"
        bind:value={addPath}
        placeholder="D:/my/folder"
        data-testid="add-path-input"
        class="bg-slate-800 border border-slate-600 rounded px-3 py-1.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-blue-500 w-72"
      />
    </div>
    <div class="flex flex-col gap-1">
      <label class="text-xs text-slate-400" for="add-type">Type</label>
      <select
        id="add-type"
        bind:value={addType}
        data-testid="add-type-select"
        class="bg-slate-800 border border-slate-600 rounded px-3 py-1.5 text-sm text-white focus:outline-none focus:border-blue-500"
      >
        <option value="local">local</option>
        <option value="network">network</option>
        <option value="ssh">ssh</option>
      </select>
    </div>
    <button
      type="submit"
      disabled={adding || !addPath.trim()}
      data-testid="add-source-btn"
      class="text-sm px-3 py-1.5 rounded bg-green-600 text-white hover:bg-green-500 disabled:opacity-50 disabled:cursor-not-allowed"
    >
      {adding ? 'Adding...' : 'Add Source'}
    </button>
  </form>

  {#if addError}
    <p class="text-red-400 text-sm mb-4" data-testid="add-error">{addError}</p>
  {/if}

  {#if loadError}
    <p class="text-red-400 text-sm mb-4">{loadError}</p>
  {/if}

  {#if sources.length === 0 && !loadError}
    <p class="text-slate-400 text-sm">No source paths registered yet. Use the form above to add one.</p>
  {/if}

  <ul class="flex flex-col gap-3">
    {#each sources as source}
      {@const status = statusMap[source.id]}
      <li class="bg-slate-800 rounded p-4 flex items-start gap-4 border border-slate-700">
        <div class="flex-1 min-w-0">
          <p class="font-medium text-white truncate">{source.path}</p>
          <p class="text-xs text-slate-400 mt-1">
            {source.source_type}{source.hostname ? ` · ${source.hostname}` : ''}
            {source.is_public ? ' · public' : ''}
          </p>
          <p data-testid="status-{source.id}"
            class="text-xs mt-1 {status?.status === 'running' ? 'text-blue-400' : status?.status === 'error' ? 'text-red-400' : 'text-slate-500'}">
            {statusLabel(status)}
          </p>
        </div>
        <div class="flex gap-2 flex-shrink-0">
          {#if source.source_type === 'ssh'}
            <button
              onclick={() => { sshTarget = source; sshHost = ''; sshPort = 22; sshUser = ''; sshKeyPath = ''; sshPassword = ''; }}
              data-testid="configure-ssh-{source.id}"
              class="text-xs px-2 py-1 rounded bg-yellow-600 text-white hover:bg-yellow-500"
            >
              Configure SSH
            </button>
          {/if}
          <button
            onclick={() => handleTrigger(source.id)}
            disabled={triggering[source.id] || status?.status === 'running'}
            data-testid="trigger-{source.id}"
            class="text-sm px-3 py-1.5 rounded bg-blue-600 text-white hover:bg-blue-500 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {triggering[source.id] ? 'Queuing...' : 'Index Now'}
          </button>
          <button
            onclick={() => handleRemove(source.id)}
            data-testid="remove-{source.id}"
            class="text-sm px-3 py-1.5 rounded bg-red-700 text-white hover:bg-red-600"
          >
            Remove
          </button>
        </div>
      </li>
    {/each}
  </ul>

  {#if sshTarget}
    <div class="fixed inset-0 bg-black/50 flex items-center justify-center z-50" data-testid="ssh-modal">
      <div class="bg-slate-800 border border-slate-600 rounded p-6 w-96 flex flex-col gap-3">
        <h2 class="text-white font-semibold">SSH Credentials — {sshTarget.path}</h2>
        <input type="text" bind:value={sshHost} placeholder="Host (e.g. 192.168.1.10)" data-testid="ssh-host"
          class="bg-slate-700 border border-slate-500 rounded px-3 py-1.5 text-sm text-white placeholder-slate-400" />
        <input type="number" bind:value={sshPort} placeholder="Port" data-testid="ssh-port"
          class="bg-slate-700 border border-slate-500 rounded px-3 py-1.5 text-sm text-white" />
        <input type="text" bind:value={sshUser} placeholder="Username" data-testid="ssh-user"
          class="bg-slate-700 border border-slate-500 rounded px-3 py-1.5 text-sm text-white placeholder-slate-400" />
        <input type="text" bind:value={sshKeyPath} placeholder="Key path (optional)" data-testid="ssh-key-path"
          class="bg-slate-700 border border-slate-500 rounded px-3 py-1.5 text-sm text-white placeholder-slate-400" />
        <input type="password" bind:value={sshPassword} placeholder="Password (optional)" data-testid="ssh-password"
          class="bg-slate-700 border border-slate-500 rounded px-3 py-1.5 text-sm text-white placeholder-slate-400" />
        {#if sshError}
          <p class="text-red-400 text-xs" data-testid="ssh-error">{sshError}</p>
        {/if}
        <div class="flex gap-2 justify-end">
          <button onclick={() => { sshTarget = null; }} class="text-sm px-3 py-1.5 rounded bg-slate-600 text-white hover:bg-slate-500">Cancel</button>
          <button onclick={handleSSHSave} disabled={sshSaving || !sshHost || !sshUser} data-testid="ssh-save"
            class="text-sm px-3 py-1.5 rounded bg-blue-600 text-white hover:bg-blue-500 disabled:opacity-50">
            {sshSaving ? 'Saving...' : 'Save'}
          </button>
        </div>
      </div>
    </div>
  {/if}
</main>
