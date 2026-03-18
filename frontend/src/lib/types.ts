/**
 * Search result from POST /api/search or GET /api/search/facets.
 * Matches backend SearchHit JSON shape from backend/app/query/service.py.
 */
export interface SearchResult {
  file_path: string;
  filename: string;
  snippet: string;
  mime_type: string;
  rerank_score: number;
  source: 'local' | 'web';
  /** Optional thumbnail URL for image results (Phase 14+). null for text results. */
  thumbnailUrl?: string | null;
}

/** Response from GET /api/search/facets */
export interface FacetsResponse {
  sources: SourceInfo[];
  mime_types: string[];
}

/** A registered source path */
export interface SourceInfo {
  id: number;
  path: string;
  source_type: string;
  hostname: string | null;
  is_public: boolean;
}

/** Per-source index run status from GET /api/index/status */
export interface IndexStatus {
  source_id: number;
  status: 'idle' | 'running' | 'error';
  last_run: string | null;
  files_indexed: number;
  errors: string[];
}

/** Result from POST /api/image-search or POST /api/image-search/similar */
export interface ImageSearchResult {
  file_path: string;
  mime_type: string;
  frame_index: number;
  frame_time_sec: number | null;
  score: number;
  source_id: number;
  /** URL to fetch the image bytes: /api/image/serve?path=... */
  thumbnail_url: string;
}

/** A person cluster from GET /api/faces */
export interface PersonResponse {
  id: number;
  name: string | null;
  detection_count: number;
  cover_thumbnail_url: string | null;
}

/** A face detection within a person cluster, from GET /api/faces/{id}/detections */
export interface FaceDetectionItem {
  id: number;
  file_path: string;
  bbox: string;      // JSON [x1, y1, x2, y2]
  det_score: number;
  confirmed: boolean;
  thumbnail_url: string;
}

/** Result from GET /api/faces/search?name= or POST /api/faces/search/upload */
export interface FaceSearchResponse {
  file_path: string;
  person_name: string | null;
  bbox: string;
  det_score: number;
  score: number;
  thumbnail_url: string;
}

/** Admin: a user account from GET /api/admin/users */
export interface UserResponse {
  id: number;
  username: string;
  is_admin: boolean;
  is_active: boolean;
}

/** Admin: a user group from GET /api/admin/groups */
export interface GroupResponse {
  id: number;
  name: string;
}

/** Admin: a source access grant from GET /api/admin/sources/{id}/grants */
export interface GrantResponse {
  id: number;
  source_id: number;
  user_id: number | null;
  group_id: number | null;
}
