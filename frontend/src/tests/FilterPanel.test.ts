import { render, screen } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import FilterPanel from '$lib/components/FilterPanel.svelte';
import type { SearchResult } from '$lib/types.js';

vi.mock('$lib/api.js', () => ({
  getFacets: vi.fn().mockResolvedValue({
    sources: [
      { id: 1, path: 'D:/Photos', source_type: 'local', hostname: null, is_public: false },
      { id: 2, path: 'D:/Documents', source_type: 'local', hostname: null, is_public: false },
    ],
    mime_types: ['image/jpeg', 'application/pdf'],
  }),
}));

const MOCK_RESULTS: SearchResult[] = [
  {
    file_path: 'D:/Photos/2024/vacation-photo.jpg',
    filename: 'vacation-photo.jpg',
    snippet: 'A vacation photo from 2024',
    mime_type: 'image/jpeg',
    rerank_score: 0.9,
    source: 'local',
    thumbnailUrl: '/thumb/vacation-photo.jpg',
  },
  {
    file_path: 'D:/Documents/report.pdf',
    filename: 'report.pdf',
    snippet: 'Annual report document',
    mime_type: 'application/pdf',
    rerank_score: 0.7,
    source: 'local',
  },
];

describe('FilterPanel (UI-01, UI-08, UI-09)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders source filter select', () => {
    render(FilterPanel, { props: { results: MOCK_RESULTS, onFilter: () => {} } });
    expect(screen.getByLabelText(/source/i)).toBeInTheDocument();
  });

  it('renders file type filter select', () => {
    render(FilterPanel, { props: { results: MOCK_RESULTS, onFilter: () => {} } });
    expect(screen.getByLabelText(/file type/i)).toBeInTheDocument();
  });

  it('renders date range inputs', () => {
    render(FilterPanel, { props: { results: MOCK_RESULTS, onFilter: () => {} } });
    expect(screen.getByLabelText(/from/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/to/i)).toBeInTheDocument();
  });

  it('calls onFilter with all results initially', () => {
    let filtered: SearchResult[] = [];
    render(FilterPanel, {
      props: { results: MOCK_RESULTS, onFilter: (r: SearchResult[]) => { filtered = r; } },
    });
    expect(filtered).toHaveLength(MOCK_RESULTS.length);
  });

  it('renders source dropdown options from mock facets after mount', async () => {
    render(FilterPanel, { props: { results: MOCK_RESULTS, onFilter: () => {} } });
    // Wait for async onMount to resolve
    await vi.waitFor(() => {
      expect(screen.queryByText('D:/Photos')).toBeInTheDocument();
    });
    expect(screen.getByText('D:/Documents')).toBeInTheDocument();
  });

  it('renders mime type dropdown options from mock facets after mount', async () => {
    render(FilterPanel, { props: { results: MOCK_RESULTS, onFilter: () => {} } });
    await vi.waitFor(() => {
      expect(screen.queryByText('image/jpeg')).toBeInTheDocument();
    });
    expect(screen.getByText('application/pdf')).toBeInTheDocument();
  });
});
