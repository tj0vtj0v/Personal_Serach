import type { SearchResult, FacetsResponse, SourceInfo, IndexStatus, ImageSearchResult } from '$lib/types.js';

/** Submit a text search query. Returns ranked results. Falls back to web results if local score too low. */
export async function searchQuery(q: string): Promise<SearchResult[]> {
  const res = await fetch('/api/search', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ q }),
  });
  if (!res.ok) throw new Error(`Search failed: ${res.status}`);
  return res.json();
}

/**
 * Open an EventSource stream for LLM answer tokens.
 * perspective: 'a' = relevance-focused, 'b' = provenance-focused.
 * Returns the EventSource instance — caller must close() when done.
 */
export function streamAnswer(q: string, perspective: 'a' | 'b'): EventSource {
  const url = `/api/search/stream?q=${encodeURIComponent(q)}&perspective=${perspective}`;
  return new EventSource(url);
}

/** Fetch available facets (source paths + mime types) scoped to current user's access. */
export async function getFacets(): Promise<FacetsResponse> {
  const res = await fetch('/api/search/facets');
  if (!res.ok) throw new Error(`Facets failed: ${res.status}`);
  return res.json();
}

/** Open the file's containing folder in Windows Explorer via the backend subprocess call. */
export async function openFolder(filePath: string): Promise<void> {
  const res = await fetch('/api/open-folder', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ path: filePath }),
  });
  if (!res.ok) throw new Error(`Open folder failed: ${res.status}`);
}

/** List all registered source paths (admin). */
export async function getSources(): Promise<SourceInfo[]> {
  const res = await fetch('/api/admin/sources');
  if (!res.ok) throw new Error(`Get sources failed: ${res.status}`);
  return res.json();
}

/** Trigger an index run for a specific source. Returns 202 immediately. */
export async function triggerIndex(sourceId: number): Promise<void> {
  const res = await fetch(`/api/index/run/${sourceId}`, { method: 'POST' });
  if (!res.ok) throw new Error(`Trigger index failed: ${res.status}`);
}

/** Get per-source indexer status for progress display. */
export async function getIndexStatus(): Promise<IndexStatus[]> {
  const res = await fetch('/api/index/status');
  if (!res.ok) throw new Error(`Get index status failed: ${res.status}`);
  return res.json();
}

/** Register a new source path (admin). */
export async function addSource(path: string, source_type: string = 'local'): Promise<SourceInfo> {
  const res = await fetch('/api/admin/sources', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ path, source_type }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

/** Remove a registered source path by id (admin). */
export async function deleteSource(sourceId: number): Promise<void> {
  const res = await fetch(`/api/admin/sources/${sourceId}`, { method: 'DELETE' });
  if (!res.ok) throw new Error(await res.text());
}

/** Search images by text description. Returns ranked CLIP results. */
export async function imageSearch(q: string, limit: number = 20): Promise<ImageSearchResult[]> {
  const res = await fetch('/api/image-search', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ q, limit }),
  });
  if (!res.ok) throw new Error(`Image search failed: ${res.status}`);
  return res.json();
}

/** Find images visually similar to an uploaded reference image. */
export async function imageSimilar(file: File, limit: number = 20): Promise<ImageSearchResult[]> {
  const form = new FormData();
  form.append('file', file);
  const res = await fetch(`/api/image-search/similar?limit=${limit}`, {
    method: 'POST',
    body: form,
  });
  if (!res.ok) throw new Error(`Image similarity search failed: ${res.status}`);
  return res.json();
}
