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
