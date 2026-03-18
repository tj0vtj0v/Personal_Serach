<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import {
    listUsers, createUser, patchUser,
    listGroups, createGroup, addGroupMember, removeGroupMember,
    getSources, patchSource,
    listGrants, createGrant, deleteGrant,
  } from '$lib/api.js';
  import type { UserResponse, GroupResponse, GrantResponse, SourceInfo } from '$lib/types.js';

  let { data } = $props();

  let users = $state<UserResponse[]>([]);
  let groups = $state<GroupResponse[]>([]);
  let sources = $state<SourceInfo[]>([]);
  let activeTab = $state<'users' | 'groups' | 'sources'>('users');
  let loadError = $state('');

  // User form state
  let newUsername = $state('');
  let newPassword = $state('');
  let newIsAdmin = $state(false);
  let addUserError = $state('');
  let addingUser = $state(false);

  // Group form state
  let newGroupName = $state('');
  let addGroupError = $state('');
  let addingGroup = $state(false);
  let expandedGroupId = $state<number | null>(null);
  let groupMemberError = $state('');
  let selectedMemberUserId = $state<number | ''>('');

  // Source / grant state
  let expandedSourceId = $state<number | null>(null);
  let grantsMap = $state<Record<number, GrantResponse[]>>({});
  let selectedGrantUserId = $state<number | ''>('');
  let selectedGrantGroupId = $state<number | ''>('');
  let grantError = $state('');

  onMount(async () => {
    if (!data.user?.is_admin) { goto('/'); return; }
    try {
      [users, groups, sources] = await Promise.all([listUsers(), listGroups(), getSources()]);
    } catch (err) {
      loadError = err instanceof Error ? err.message : 'Failed to load admin data';
    }
  });

  async function handleCreateUser() {
    if (!newUsername.trim() || !newPassword.trim()) return;
    addingUser = true;
    addUserError = '';
    try {
      const created = await createUser(newUsername.trim(), newPassword.trim(), newIsAdmin);
      users = [...users, created];
      newUsername = '';
      newPassword = '';
      newIsAdmin = false;
    } catch (err) {
      addUserError = err instanceof Error ? err.message : 'Failed to create user';
    } finally {
      addingUser = false;
    }
  }

  async function handlePatchUser(id: number, patch: { is_active?: boolean; is_admin?: boolean }) {
    try {
      const updated = await patchUser(id, patch);
      users = users.map(u => u.id === id ? updated : u);
    } catch (err) {
      console.error('Patch user failed:', err);
    }
  }

  async function handleCreateGroup() {
    if (!newGroupName.trim()) return;
    addingGroup = true;
    addGroupError = '';
    try {
      const created = await createGroup(newGroupName.trim());
      groups = [...groups, created];
      newGroupName = '';
    } catch (err) {
      addGroupError = err instanceof Error ? err.message : 'Failed to create group';
    } finally {
      addingGroup = false;
    }
  }

  async function handleAddMember(groupId: number, userId: number) {
    groupMemberError = '';
    try {
      await addGroupMember(groupId, userId);
      selectedMemberUserId = '';
    } catch (err) {
      groupMemberError = err instanceof Error ? err.message : 'Failed to add member';
    }
  }

  async function handleRemoveMember(groupId: number, userId: number) {
    try {
      await removeGroupMember(groupId, userId);
    } catch (err) {
      console.error('Remove member failed:', err);
    }
  }

  async function handleTogglePublic(source: SourceInfo) {
    try {
      const updated = await patchSource(source.id, { is_public: !source.is_public });
      sources = sources.map(s => s.id === source.id ? updated : s);
    } catch (err) {
      console.error('Toggle public failed:', err);
    }
  }

  async function loadGrants(sourceId: number) {
    try {
      const grants = await listGrants(sourceId);
      grantsMap = { ...grantsMap, [sourceId]: grants };
    } catch (err) {
      console.error('Load grants failed:', err);
    }
  }

  async function handleExpandSource(sourceId: number) {
    if (expandedSourceId === sourceId) {
      expandedSourceId = null;
    } else {
      expandedSourceId = sourceId;
      await loadGrants(sourceId);
    }
  }

  async function handleCreateGrant(sourceId: number, type: 'user' | 'group') {
    grantError = '';
    const targetId = type === 'user' ? selectedGrantUserId : selectedGrantGroupId;
    if (!targetId) return;
    try {
      const body = type === 'user'
        ? { user_id: targetId as number }
        : { group_id: targetId as number };
      const grant = await createGrant(sourceId, body);
      grantsMap = { ...grantsMap, [sourceId]: [...(grantsMap[sourceId] ?? []), grant] };
      if (type === 'user') selectedGrantUserId = '';
      else selectedGrantGroupId = '';
    } catch (err) {
      grantError = err instanceof Error ? err.message : 'Failed to create grant';
    }
  }

  async function handleDeleteGrant(sourceId: number, grantId: number) {
    try {
      await deleteGrant(sourceId, grantId);
      grantsMap = { ...grantsMap, [sourceId]: (grantsMap[sourceId] ?? []).filter(g => g.id !== grantId) };
    } catch (err) {
      console.error('Delete grant failed:', err);
    }
  }
</script>

<main class="min-h-screen bg-slate-950 text-white p-6">
  <h1 class="text-xl font-bold text-slate-200 mb-6">Admin</h1>

  {#if loadError}
    <p class="text-red-400 text-sm mb-4">{loadError}</p>
  {/if}

  <!-- Tab buttons -->
  <div class="flex gap-2 mb-6" data-testid="admin-tabs">
    <button
      onclick={() => activeTab = 'users'}
      class="px-4 py-2 rounded text-sm {activeTab === 'users' ? 'bg-blue-600' : 'bg-slate-700 hover:bg-slate-600'}"
      data-testid="tab-users"
    >Users</button>
    <button
      onclick={() => activeTab = 'groups'}
      class="px-4 py-2 rounded text-sm {activeTab === 'groups' ? 'bg-blue-600' : 'bg-slate-700 hover:bg-slate-600'}"
      data-testid="tab-groups"
    >Groups</button>
    <button
      onclick={() => activeTab = 'sources'}
      class="px-4 py-2 rounded text-sm {activeTab === 'sources' ? 'bg-blue-600' : 'bg-slate-700 hover:bg-slate-600'}"
      data-testid="tab-sources"
    >Sources</button>
  </div>

  <!-- Users panel -->
  {#if activeTab === 'users'}
    <section class="mb-6">
      <h2 class="text-base font-semibold text-slate-300 mb-3">Users</h2>

      <!-- Create user form -->
      <form
        onsubmit={(e) => { e.preventDefault(); handleCreateUser(); }}
        class="flex gap-2 mb-4 items-end flex-wrap"
        data-testid="create-user-form"
      >
        <div class="flex flex-col gap-1">
          <label class="text-xs text-slate-400" for="new-username">Username</label>
          <input
            id="new-username"
            type="text"
            bind:value={newUsername}
            placeholder="username"
            data-testid="new-username"
            class="bg-slate-800 border border-slate-600 rounded px-3 py-1.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-blue-500 w-40"
          />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs text-slate-400" for="new-password">Password</label>
          <input
            id="new-password"
            type="password"
            bind:value={newPassword}
            placeholder="password"
            data-testid="new-password"
            class="bg-slate-800 border border-slate-600 rounded px-3 py-1.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-blue-500 w-40"
          />
        </div>
        <div class="flex items-center gap-2 mb-0.5">
          <input
            id="new-is-admin"
            type="checkbox"
            bind:checked={newIsAdmin}
            data-testid="new-is-admin"
            class="accent-blue-500"
          />
          <label class="text-xs text-slate-400" for="new-is-admin">Admin</label>
        </div>
        <button
          type="submit"
          disabled={addingUser || !newUsername.trim() || !newPassword.trim()}
          data-testid="create-user-btn"
          class="text-sm px-3 py-1.5 rounded bg-green-600 text-white hover:bg-green-500 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {addingUser ? 'Creating...' : 'Create User'}
        </button>
      </form>

      {#if addUserError}
        <p class="text-red-400 text-sm mb-3" data-testid="add-user-error">{addUserError}</p>
      {/if}

      <!-- User list -->
      <ul class="flex flex-col gap-2">
        {#each users as user (user.id)}
          <li class="bg-slate-800 border border-slate-700 rounded px-4 py-3 flex items-center gap-4" data-testid="user-row-{user.id}">
            <span class="flex-1 font-medium text-sm">{user.username}</span>
            {#if user.is_admin}
              <span class="text-xs text-blue-400 bg-blue-900/30 px-2 py-0.5 rounded">admin</span>
            {/if}
            {#if !user.is_active}
              <span class="text-xs text-red-400 bg-red-900/30 px-2 py-0.5 rounded">inactive</span>
            {/if}
            <div class="flex gap-2">
              <button
                onclick={() => handlePatchUser(user.id, { is_active: !user.is_active })}
                data-testid="toggle-active-{user.id}"
                class="text-xs px-2 py-1 rounded {user.is_active ? 'bg-slate-600 hover:bg-red-700' : 'bg-green-700 hover:bg-green-600'} text-white"
              >
                {user.is_active ? 'Deactivate' : 'Activate'}
              </button>
              <button
                onclick={() => handlePatchUser(user.id, { is_admin: !user.is_admin })}
                data-testid="toggle-admin-{user.id}"
                class="text-xs px-2 py-1 rounded {user.is_admin ? 'bg-slate-600 hover:bg-slate-500' : 'bg-blue-700 hover:bg-blue-600'} text-white"
              >
                {user.is_admin ? 'Remove admin' : 'Make admin'}
              </button>
            </div>
          </li>
        {/each}
      </ul>
    </section>
  {/if}

  <!-- Groups panel -->
  {#if activeTab === 'groups'}
    <section class="mb-6">
      <h2 class="text-base font-semibold text-slate-300 mb-3">Groups</h2>

      <!-- Create group form -->
      <form
        onsubmit={(e) => { e.preventDefault(); handleCreateGroup(); }}
        class="flex gap-2 mb-4 items-end"
        data-testid="create-group-form"
      >
        <div class="flex flex-col gap-1">
          <label class="text-xs text-slate-400" for="new-group-name">Group Name</label>
          <input
            id="new-group-name"
            type="text"
            bind:value={newGroupName}
            placeholder="group name"
            data-testid="new-group-name"
            class="bg-slate-800 border border-slate-600 rounded px-3 py-1.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-blue-500 w-48"
          />
        </div>
        <button
          type="submit"
          disabled={addingGroup || !newGroupName.trim()}
          data-testid="create-group-btn"
          class="text-sm px-3 py-1.5 rounded bg-green-600 text-white hover:bg-green-500 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          {addingGroup ? 'Creating...' : 'Create Group'}
        </button>
      </form>

      {#if addGroupError}
        <p class="text-red-400 text-sm mb-3">{addGroupError}</p>
      {/if}

      <!-- Group list -->
      <ul class="flex flex-col gap-2">
        {#each groups as group (group.id)}
          <li class="bg-slate-800 border border-slate-700 rounded" data-testid="group-row-{group.id}">
            <div class="px-4 py-3 flex items-center gap-4">
              <span class="flex-1 font-medium text-sm">{group.name}</span>
              <button
                onclick={() => expandedGroupId = expandedGroupId === group.id ? null : group.id}
                data-testid="expand-group-{group.id}"
                class="text-xs px-2 py-1 rounded bg-slate-600 hover:bg-slate-500 text-white"
              >
                {expandedGroupId === group.id ? 'Collapse' : 'Manage Members'}
              </button>
            </div>

            {#if expandedGroupId === group.id}
              <div class="border-t border-slate-700 px-4 py-3">
                <p class="text-xs text-slate-400 mb-2">Members</p>

                <!-- Add member -->
                <div class="flex gap-2 mb-3">
                  <select
                    bind:value={selectedMemberUserId}
                    data-testid="member-user-select-{group.id}"
                    class="bg-slate-700 border border-slate-500 rounded px-2 py-1 text-sm text-white flex-1"
                  >
                    <option value="">— select user —</option>
                    {#each users as u (u.id)}
                      <option value={u.id}>{u.username}</option>
                    {/each}
                  </select>
                  <button
                    onclick={() => selectedMemberUserId !== '' && handleAddMember(group.id, selectedMemberUserId as number)}
                    disabled={!selectedMemberUserId}
                    data-testid="add-member-btn-{group.id}"
                    class="text-xs px-2 py-1 rounded bg-blue-700 hover:bg-blue-600 text-white disabled:opacity-50"
                  >
                    Add
                  </button>
                </div>

                {#if groupMemberError}
                  <p class="text-red-400 text-xs mb-2">{groupMemberError}</p>
                {/if}
              </div>
            {/if}
          </li>
        {/each}
      </ul>
    </section>
  {/if}

  <!-- Sources panel -->
  {#if activeTab === 'sources'}
    <section class="mb-6">
      <h2 class="text-base font-semibold text-slate-300 mb-3">Sources</h2>

      <ul class="flex flex-col gap-2">
        {#each sources as source (source.id)}
          <li class="bg-slate-800 border border-slate-700 rounded" data-testid="source-row-{source.id}">
            <div class="px-4 py-3 flex items-center gap-4">
              <div class="flex-1 min-w-0">
                <p class="font-medium text-sm truncate">{source.path}</p>
                <p class="text-xs text-slate-400 mt-0.5">
                  {source.source_type}{source.hostname ? ` · ${source.hostname}` : ''}
                </p>
              </div>
              <div class="flex items-center gap-2 flex-shrink-0">
                <span class="text-xs {source.is_public ? 'text-green-400' : 'text-slate-400'}">
                  {source.is_public ? 'Public' : 'Private'}
                </span>
                <button
                  onclick={() => handleTogglePublic(source)}
                  data-testid="toggle-public-{source.id}"
                  class="text-xs px-2 py-1 rounded {source.is_public ? 'bg-slate-600 hover:bg-slate-500' : 'bg-green-700 hover:bg-green-600'} text-white"
                >
                  {source.is_public ? 'Make Private' : 'Make Public'}
                </button>
                <button
                  onclick={() => handleExpandSource(source.id)}
                  data-testid="expand-source-{source.id}"
                  class="text-xs px-2 py-1 rounded bg-slate-600 hover:bg-slate-500 text-white"
                >
                  {expandedSourceId === source.id ? 'Collapse' : 'Grants'}
                </button>
              </div>
            </div>

            {#if expandedSourceId === source.id}
              <div class="border-t border-slate-700 px-4 py-3">
                <p class="text-xs text-slate-400 mb-2">Access Grants</p>

                <!-- Existing grants -->
                {#if (grantsMap[source.id] ?? []).length === 0}
                  <p class="text-xs text-slate-500 mb-3">No grants — source is private to admins only.</p>
                {:else}
                  <ul class="flex flex-col gap-1 mb-3">
                    {#each grantsMap[source.id] ?? [] as grant (grant.id)}
                      <li class="flex items-center gap-2 text-sm" data-testid="grant-{grant.id}">
                        <span class="flex-1 text-slate-300">
                          {grant.user_id != null
                            ? (users.find(u => u.id === grant.user_id)?.username ?? `user#${grant.user_id}`)
                            : (groups.find(g => g.id === grant.group_id)?.name ?? `group#${grant.group_id}`)}
                        </span>
                        <span class="text-xs text-slate-500">{grant.user_id != null ? 'user' : 'group'}</span>
                        <button
                          onclick={() => handleDeleteGrant(source.id, grant.id)}
                          data-testid="delete-grant-{grant.id}"
                          class="text-xs px-2 py-0.5 rounded bg-red-700 hover:bg-red-600 text-white"
                        >
                          Remove
                        </button>
                      </li>
                    {/each}
                  </ul>
                {/if}

                <!-- Add grant: user -->
                <div class="flex gap-2 mb-2">
                  <select
                    bind:value={selectedGrantUserId}
                    data-testid="grant-user-select-{source.id}"
                    class="bg-slate-700 border border-slate-500 rounded px-2 py-1 text-sm text-white flex-1"
                  >
                    <option value="">— grant to user —</option>
                    {#each users as u (u.id)}
                      <option value={u.id}>{u.username}</option>
                    {/each}
                  </select>
                  <button
                    onclick={() => handleCreateGrant(source.id, 'user')}
                    disabled={!selectedGrantUserId}
                    data-testid="add-user-grant-btn-{source.id}"
                    class="text-xs px-2 py-1 rounded bg-blue-700 hover:bg-blue-600 text-white disabled:opacity-50"
                  >
                    Grant User
                  </button>
                </div>

                <!-- Add grant: group -->
                <div class="flex gap-2 mb-2">
                  <select
                    bind:value={selectedGrantGroupId}
                    data-testid="grant-group-select-{source.id}"
                    class="bg-slate-700 border border-slate-500 rounded px-2 py-1 text-sm text-white flex-1"
                  >
                    <option value="">— grant to group —</option>
                    {#each groups as g (g.id)}
                      <option value={g.id}>{g.name}</option>
                    {/each}
                  </select>
                  <button
                    onclick={() => handleCreateGrant(source.id, 'group')}
                    disabled={!selectedGrantGroupId}
                    data-testid="add-group-grant-btn-{source.id}"
                    class="text-xs px-2 py-1 rounded bg-blue-700 hover:bg-blue-600 text-white disabled:opacity-50"
                  >
                    Grant Group
                  </button>
                </div>

                {#if grantError}
                  <p class="text-red-400 text-xs">{grantError}</p>
                {/if}
              </div>
            {/if}
          </li>
        {/each}
      </ul>
    </section>
  {/if}
</main>
