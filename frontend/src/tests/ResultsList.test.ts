import { render, screen } from '@testing-library/svelte';
import { describe, it, expect } from 'vitest';
import ResultsList from '$lib/components/ResultsList.svelte';
import type { SearchResult } from '$lib/types.js';

const makeResult = (index: number): SearchResult => ({
  file_path: `D:/data/file${index}.txt`,
  filename: `file${index}.txt`,
  snippet: `Snippet ${index}`,
  mime_type: 'text/plain',
  rerank_score: 0.8,
  source: 'local',
});

describe('ResultsList (UI-01)', () => {
  it('shows "No results" message when results array is empty', () => {
    render(ResultsList, { props: { results: [] } });
    expect(screen.getByText(/no results/i)).toBeInTheDocument();
  });

  it('renders one article/card per result in the array', () => {
    const results = [makeResult(1), makeResult(2), makeResult(3)];
    render(ResultsList, { props: { results } });
    // Each ResultCard renders the filename
    expect(screen.getByText('file1.txt')).toBeInTheDocument();
    expect(screen.getByText('file2.txt')).toBeInTheDocument();
    expect(screen.getByText('file3.txt')).toBeInTheDocument();
  });

  it('does not reference result.id (uses file_path key)', () => {
    // The runtime test: render -> re-render with different array -> no stale nodes
    // If component keyed on result.id (undefined), stale-key bug would produce duplicate nodes
    const { rerender } = render(ResultsList, { props: { results: [makeResult(1)] } });
    // Re-render with updated list -- stale-key bug would produce duplicate nodes
    rerender({ results: [makeResult(2)] });
    expect(screen.getByText('file2.txt')).toBeInTheDocument();
    expect(screen.queryByText('file1.txt')).not.toBeInTheDocument();
  });
});
