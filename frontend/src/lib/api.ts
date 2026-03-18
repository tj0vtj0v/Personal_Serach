import type { SearchResult, FacetsResponse, SourceInfo, IndexStatus, ImageSearchResult, PersonResponse, FaceDetectionItem, FaceSearchResponse, UserResponse, GroupResponse, GrantResponse } from '$lib/types.js';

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

/** List all person clusters. */
export async function listPersons(): Promise<PersonResponse[]> {
  const res = await fetch('/api/faces');
  if (!res.ok) throw new Error(`List persons failed: ${res.status}`);
  return res.json();
}

/** List all face detections for a person cluster. */
export async function listDetections(personId: number): Promise<FaceDetectionItem[]> {
  const res = await fetch(`/api/faces/${personId}/detections`);
  if (!res.ok) throw new Error(`List detections failed: ${res.status}`);
  return res.json();
}

/** Assign a name to a person cluster. */
export async function assignName(personId: number, name: string): Promise<PersonResponse> {
  const res = await fetch(`/api/faces/${personId}/name`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  });
  if (!res.ok) throw new Error(`Assign name failed: ${res.status}`);
  return res.json();
}

/** Confirm (true) or reject (false) a face detection membership in a cluster. */
export async function confirmDetection(detectionId: number, confirmed: boolean): Promise<void> {
  const method = confirmed ? 'POST' : 'DELETE';
  const res = await fetch(`/api/faces/detections/${detectionId}/confirm`, { method });
  if (!res.ok) throw new Error(`Confirm detection failed: ${res.status}`);
}

/** Search for a person by name. Returns matching images. */
export async function faceSearchByName(name: string): Promise<FaceSearchResponse[]> {
  const res = await fetch(`/api/faces/search?name=${encodeURIComponent(name)}`);
  if (!res.ok) throw new Error(`Face name search failed: ${res.status}`);
  return res.json();
}

/** Upload a face photo and find matching images. */
export async function faceSearchUpload(file: File): Promise<FaceSearchResponse[]> {
  const form = new FormData();
  form.append('file', file);
  const res = await fetch('/api/faces/search/upload', { method: 'POST', body: form });
  if (!res.ok) throw new Error(`Face upload search failed: ${res.status}`);
  return res.json();
}

export interface SSHCredentials {
  host: string;
  port: number;
  username: string;
  key_path: string | null;
  password: string | null;
}

/** Store SSH credentials for a source (admin). */
export async function storeSSHCredentials(sourceId: number, creds: SSHCredentials): Promise<void> {
  const res = await fetch(`/api/admin/sources/${sourceId}/ssh-credentials`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(creds),
  });
  if (!res.ok) throw new Error(`Failed to store SSH credentials: ${res.status}`);
}

export async function listUsers(): Promise<UserResponse[]> {
  const res = await fetch('/api/admin/users');
  if (!res.ok) throw new Error(`List users failed: ${res.status}`);
  return res.json();
}

export async function createUser(username: string, password: string, is_admin: boolean): Promise<UserResponse> {
  const res = await fetch('/api/admin/users', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password, is_admin }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function patchUser(userId: number, patch: { is_active?: boolean; is_admin?: boolean }): Promise<UserResponse> {
  const res = await fetch(`/api/admin/users/${userId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function listGroups(): Promise<GroupResponse[]> {
  const res = await fetch('/api/admin/groups');
  if (!res.ok) throw new Error(`List groups failed: ${res.status}`);
  return res.json();
}

export async function createGroup(name: string): Promise<GroupResponse> {
  const res = await fetch('/api/admin/groups', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function addGroupMember(groupId: number, userId: number): Promise<void> {
  const res = await fetch(`/api/admin/groups/${groupId}/members`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ user_id: userId }),
  });
  if (!res.ok) throw new Error(await res.text());
}

export async function removeGroupMember(groupId: number, userId: number): Promise<void> {
  const res = await fetch(`/api/admin/groups/${groupId}/members/${userId}`, { method: 'DELETE' });
  if (!res.ok) throw new Error(await res.text());
}

export async function patchSource(sourceId: number, patch: { is_public?: boolean }): Promise<SourceInfo> {
  const res = await fetch(`/api/admin/sources/${sourceId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function listGrants(sourceId: number): Promise<GrantResponse[]> {
  const res = await fetch(`/api/admin/sources/${sourceId}/grants`);
  if (!res.ok) throw new Error(`List grants failed: ${res.status}`);
  return res.json();
}

export async function createGrant(sourceId: number, body: { user_id?: number; group_id?: number }): Promise<GrantResponse> {
  const res = await fetch(`/api/admin/sources/${sourceId}/grants`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function deleteGrant(sourceId: number, grantId: number): Promise<void> {
  const res = await fetch(`/api/admin/sources/${sourceId}/grants/${grantId}`, { method: 'DELETE' });
  if (!res.ok) throw new Error(await res.text());
}
