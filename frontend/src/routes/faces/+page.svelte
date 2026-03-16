<script lang="ts">
  import { onMount } from 'svelte';
  import {
    listPersons,
    listDetections,
    assignName,
    confirmDetection,
    faceSearchByName,
    faceSearchUpload,
  } from '$lib/api.js';
  import type { PersonResponse, FaceDetectionItem, FaceSearchResponse } from '$lib/types.js';

  // ── Cluster grid state ──────────────────────────────────────────────────────
  let persons = $state<PersonResponse[]>([]);
  let clustersLoading = $state(false);
  let clustersError = $state('');

  // Per-cluster name inputs (personId → current name input value)
  let nameInputs = $state<Record<number, string>>({});
  // Per-cluster save status
  let nameSaving = $state<Record<number, boolean>>({});
  let nameError = $state<Record<number, string>>({});

  // Per-cluster detection expansion
  let expandedClusterId = $state<number | null>(null);
  let detectionsMap = $state<Record<number, FaceDetectionItem[]>>({});
  let detectionsLoading = $state<Record<number, boolean>>({});
  let detectionsError = $state<Record<number, string>>({});

  // Re-cluster state
  let reclusterLoading = $state(false);
  let reclusterStatus = $state('');

  // ── Name search state ────────────────────────────────────────────────────────
  let nameSearchQuery = $state('');
  let nameSearchResults = $state<FaceSearchResponse[]>([]);
  let nameSearchLoading = $state(false);
  let nameSearchError = $state('');
  let nameSearchSubmitted = $state(false);

  // ── Upload search state ──────────────────────────────────────────────────────
  let uploadResults = $state<FaceSearchResponse[]>([]);
  let uploadLoading = $state(false);
  let uploadError = $state('');

  // ── Load persons on mount ────────────────────────────────────────────────────
  onMount(async () => {
    clustersLoading = true;
    clustersError = '';
    try {
      persons = await listPersons();
      // Pre-fill name inputs
      const inputs: Record<number, string> = {};
      for (const p of persons) {
        inputs[p.id] = p.name ?? '';
      }
      nameInputs = inputs;
    } catch (e) {
      clustersError = e instanceof Error ? e.message : 'Failed to load face clusters';
    } finally {
      clustersLoading = false;
    }
  });

  // ── Cluster actions ───────────────────────────────────────────────────────────
  async function handleSaveName(personId: number) {
    nameSaving = { ...nameSaving, [personId]: true };
    nameError = { ...nameError, [personId]: '' };
    try {
      const updated = await assignName(personId, nameInputs[personId] ?? '');
      persons = persons.map(p => p.id === personId ? { ...p, name: updated.name } : p);
    } catch (e) {
      nameError = { ...nameError, [personId]: e instanceof Error ? e.message : 'Save failed' };
    } finally {
      nameSaving = { ...nameSaving, [personId]: false };
    }
  }

  async function handleToggleDetections(personId: number) {
    if (expandedClusterId === personId) {
      expandedClusterId = null;
      return;
    }
    expandedClusterId = personId;
    // Only fetch if not already loaded
    if (detectionsMap[personId]) return;
    detectionsLoading = { ...detectionsLoading, [personId]: true };
    detectionsError = { ...detectionsError, [personId]: '' };
    try {
      detectionsMap = { ...detectionsMap, [personId]: await listDetections(personId) };
    } catch (e) {
      detectionsError = { ...detectionsError, [personId]: e instanceof Error ? e.message : 'Load failed' };
    } finally {
      detectionsLoading = { ...detectionsLoading, [personId]: false };
    }
  }

  async function handleConfirmDetection(personId: number, detId: number, confirmed: boolean) {
    try {
      await confirmDetection(detId, confirmed);
      // Update local state
      detectionsMap = {
        ...detectionsMap,
        [personId]: detectionsMap[personId].map(d =>
          d.id === detId ? { ...d, confirmed } : d
        ),
      };
    } catch (e) {
      // Silently log — per-detection errors don't need a toast
      console.error('confirmDetection error:', e);
    }
  }

  async function handleReCluster() {
    reclusterLoading = true;
    reclusterStatus = '';
    try {
      const res = await fetch('/api/faces/cluster', { method: 'POST' });
      if (!res.ok) throw new Error(`Re-cluster failed: ${res.status}`);
      reclusterStatus = 'Re-clustering started. Refresh the page in a moment.';
    } catch (e) {
      reclusterStatus = e instanceof Error ? e.message : 'Re-cluster failed';
    } finally {
      reclusterLoading = false;
    }
  }

  // ── Name search ───────────────────────────────────────────────────────────────
  async function handleNameSearch(e: SubmitEvent) {
    e.preventDefault();
    if (!nameSearchQuery.trim()) return;
    nameSearchLoading = true;
    nameSearchError = '';
    nameSearchSubmitted = true;
    try {
      nameSearchResults = await faceSearchByName(nameSearchQuery.trim());
    } catch (err) {
      nameSearchError = err instanceof Error ? err.message : 'Search failed';
      nameSearchResults = [];
    } finally {
      nameSearchLoading = false;
    }
  }

  // ── Upload search ─────────────────────────────────────────────────────────────
  async function handleUploadSearch(e: Event) {
    const input = e.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    uploadLoading = true;
    uploadError = '';
    uploadResults = [];
    try {
      uploadResults = await faceSearchUpload(file);
    } catch (err) {
      uploadError = err instanceof Error ? err.message : 'Upload search failed';
    } finally {
      uploadLoading = false;
    }
  }
</script>

<svelte:head>
  <title>Face Tagging — PersonalSearch</title>
</svelte:head>

<main class="max-w-6xl mx-auto px-4 py-8">
  <div class="flex items-center justify-between mb-6">
    <h1 class="text-2xl font-bold text-white">Face Tagging</h1>
    <div class="flex items-center gap-3">
      {#if reclusterStatus}
        <span class="text-xs text-slate-300">{reclusterStatus}</span>
      {/if}
      <button
        onclick={handleReCluster}
        disabled={reclusterLoading}
        class="px-3 py-1.5 bg-slate-700 text-slate-200 rounded text-sm hover:bg-slate-600 disabled:opacity-50"
      >
        {reclusterLoading ? 'Starting…' : 'Re-cluster Faces'}
      </button>
    </div>
  </div>

  <!-- ── Section 1: Cluster Grid ──────────────────────────────────────────────── -->
  <section class="mb-12">
    <h2 class="text-lg font-semibold text-slate-200 mb-4">Person Clusters</h2>

    {#if clustersLoading}
      <p class="text-slate-400 text-sm">Loading clusters…</p>
    {:else if clustersError}
      <p class="text-red-400 text-sm">{clustersError}</p>
    {:else if persons.length === 0}
      <p class="text-slate-400 text-sm">No face clusters found. Index some images first, then click "Re-cluster Faces".</p>
    {:else}
      <div class="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
        {#each persons as person (person.id)}
          <div class="bg-slate-800 border border-slate-700 rounded-lg overflow-hidden">
            <!-- Thumbnail -->
            {#if person.cover_thumbnail_url}
              <img
                src={person.cover_thumbnail_url}
                alt={person.name ?? `Person ${person.id}`}
                class="w-full h-40 object-cover bg-slate-900"
                loading="lazy"
              />
            {:else}
              <div class="w-full h-40 bg-slate-700 flex items-center justify-center">
                <svg class="w-16 h-16 text-slate-500" fill="currentColor" viewBox="0 0 24 24">
                  <path d="M12 12c2.7 0 4.8-2.1 4.8-4.8S14.7 2.4 12 2.4 7.2 4.5 7.2 7.2 9.3 12 12 12zm0 2.4c-3.2 0-9.6 1.6-9.6 4.8v2.4h19.2v-2.4c0-3.2-6.4-4.8-9.6-4.8z"/>
                </svg>
              </div>
            {/if}

            <div class="p-3">
              <!-- Detection count -->
              <p class="text-xs text-slate-400 mb-2">{person.detection_count} face{person.detection_count !== 1 ? 's' : ''}</p>

              <!-- Name input -->
              <input
                type="text"
                value={nameInputs[person.id] ?? ''}
                oninput={(e) => { nameInputs = { ...nameInputs, [person.id]: (e.target as HTMLInputElement).value }; }}
                placeholder="Enter name…"
                class="w-full bg-slate-700 border border-slate-600 rounded px-2 py-1 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-blue-500 mb-2"
              />

              {#if nameError[person.id]}
                <p class="text-xs text-red-400 mb-2">{nameError[person.id]}</p>
              {/if}

              <div class="flex gap-2">
                <button
                  onclick={() => handleSaveName(person.id)}
                  disabled={nameSaving[person.id]}
                  class="flex-1 px-2 py-1 bg-blue-600 text-white rounded text-xs hover:bg-blue-500 disabled:opacity-50"
                >
                  {nameSaving[person.id] ? 'Saving…' : 'Save Name'}
                </button>
                <button
                  onclick={() => handleToggleDetections(person.id)}
                  class="flex-1 px-2 py-1 bg-slate-600 text-slate-200 rounded text-xs hover:bg-slate-500"
                >
                  {expandedClusterId === person.id ? 'Hide detections' : 'Review detections'}
                </button>
              </div>
            </div>

            <!-- Detection sub-grid (expanded) -->
            {#if expandedClusterId === person.id}
              <div class="border-t border-slate-700 p-3">
                {#if detectionsLoading[person.id]}
                  <p class="text-xs text-slate-400">Loading detections…</p>
                {:else if detectionsError[person.id]}
                  <p class="text-xs text-red-400">{detectionsError[person.id]}</p>
                {:else if !detectionsMap[person.id] || detectionsMap[person.id].length === 0}
                  <p class="text-xs text-slate-400">No detections found.</p>
                {:else}
                  <div class="grid grid-cols-3 gap-2">
                    {#each detectionsMap[person.id] as det (det.id)}
                      <div class="relative">
                        <img
                          src={det.thumbnail_url}
                          alt="Detection"
                          class="w-full h-16 object-cover rounded bg-slate-900"
                          loading="lazy"
                        />
                        <!-- Confirmed/rejected overlay -->
                        {#if det.confirmed === true}
                          <div class="absolute inset-0 flex items-center justify-center bg-green-500/30 rounded">
                            <span class="text-green-300 font-bold text-lg">&#10003;</span>
                          </div>
                        {:else if det.confirmed === false}
                          <div class="absolute inset-0 flex items-center justify-center bg-red-500/30 rounded">
                            <span class="text-red-300 font-bold text-lg">&#10007;</span>
                          </div>
                        {/if}
                        <!-- Confirm/Reject buttons -->
                        <div class="flex gap-1 mt-1">
                          <button
                            onclick={() => handleConfirmDetection(person.id, det.id, true)}
                            class="flex-1 py-0.5 bg-green-700 text-white rounded text-xs hover:bg-green-600"
                            title="Confirm"
                          >
                            &#10003;
                          </button>
                          <button
                            onclick={() => handleConfirmDetection(person.id, det.id, false)}
                            class="flex-1 py-0.5 bg-red-700 text-white rounded text-xs hover:bg-red-600"
                            title="Reject"
                          >
                            &#10007;
                          </button>
                        </div>
                      </div>
                    {/each}
                  </div>
                {/if}
              </div>
            {/if}
          </div>
        {/each}
      </div>
    {/if}
  </section>

  <!-- ── Section 2: Name Search ─────────────────────────────────────────────── -->
  <section class="mb-12">
    <h2 class="text-lg font-semibold text-slate-200 mb-4">Search by Person Name</h2>

    <form onsubmit={handleNameSearch} class="flex gap-2 mb-4">
      <input
        type="text"
        bind:value={nameSearchQuery}
        placeholder="Enter a person's name…"
        class="flex-1 bg-slate-800 border border-slate-600 rounded px-3 py-2 text-sm text-white placeholder-slate-500 focus:outline-none focus:border-blue-500"
      />
      <button
        type="submit"
        disabled={nameSearchLoading || !nameSearchQuery.trim()}
        class="px-4 py-2 bg-blue-600 text-white rounded text-sm hover:bg-blue-500 disabled:opacity-50"
      >
        {nameSearchLoading ? 'Searching…' : 'Search'}
      </button>
    </form>

    {#if nameSearchError}
      <p class="text-red-400 text-sm mb-4">{nameSearchError}</p>
    {/if}

    {#if nameSearchResults.length > 0}
      <p class="text-sm text-slate-400 mb-3">{nameSearchResults.length} result{nameSearchResults.length !== 1 ? 's' : ''}</p>
      <div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-4">
        {#each nameSearchResults as result (result.file_path + result.bbox)}
          <div class="bg-slate-800 border border-slate-700 rounded overflow-hidden hover:border-slate-500 transition-colors">
            <img
              src={result.thumbnail_url}
              alt={result.file_path.split(/[\\/]/).pop() ?? 'face'}
              class="w-full h-40 object-cover bg-slate-900"
              loading="lazy"
            />
            <div class="p-2">
              <p class="text-xs text-white truncate" title={result.file_path}>
                {result.file_path.split(/[\\/]/).pop() ?? result.file_path}
              </p>
              {#if result.person_name}
                <p class="text-xs text-slate-400">{result.person_name}</p>
              {/if}
              <p class="text-xs text-slate-400">Score: {result.score.toFixed(3)}</p>
            </div>
          </div>
        {/each}
      </div>
    {:else if nameSearchSubmitted && !nameSearchLoading}
      <p class="text-slate-400 text-sm">No results for "{nameSearchQuery}".</p>
    {/if}
  </section>

  <!-- ── Section 3: Photo Upload Search ────────────────────────────────────── -->
  <section>
    <h2 class="text-lg font-semibold text-slate-200 mb-4">Search by Face Photo</h2>
    <p class="text-xs text-slate-400 mb-3">Upload a face photo to find matching images from your index.</p>

    <label class="block text-xs text-slate-400 mb-2">Upload a face photo to find matches</label>
    <input
      type="file"
      accept="image/*"
      onchange={handleUploadSearch}
      disabled={uploadLoading}
      class="text-sm text-slate-400 mb-3 block disabled:opacity-50"
    />

    {#if uploadLoading}
      <p class="text-slate-400 text-sm mb-4">Searching…</p>
    {/if}

    {#if uploadError}
      <p class="text-red-400 text-sm mb-4">{uploadError}</p>
    {/if}

    {#if uploadResults.length > 0}
      <p class="text-sm text-slate-400 mb-3">{uploadResults.length} result{uploadResults.length !== 1 ? 's' : ''}</p>
      <div class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-4">
        {#each uploadResults as result (result.file_path + result.bbox)}
          <div class="bg-slate-800 border border-slate-700 rounded overflow-hidden hover:border-slate-500 transition-colors">
            <img
              src={result.thumbnail_url}
              alt={result.file_path.split(/[\\/]/).pop() ?? 'face'}
              class="w-full h-40 object-cover bg-slate-900"
              loading="lazy"
            />
            <div class="p-2">
              <p class="text-xs text-white truncate" title={result.file_path}>
                {result.file_path.split(/[\\/]/).pop() ?? result.file_path}
              </p>
              {#if result.person_name}
                <p class="text-xs text-slate-400">{result.person_name}</p>
              {/if}
              <p class="text-xs text-slate-400">Score: {result.score.toFixed(3)}</p>
            </div>
          </div>
        {/each}
      </div>
    {/if}
  </section>
</main>
