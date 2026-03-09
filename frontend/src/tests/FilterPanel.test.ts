import { render, screen, fireEvent } from '@testing-library/svelte';
import { describe, it, expect } from 'vitest';
import FilterPanel from '$lib/components/FilterPanel.svelte';
import { STUB_RESULTS } from '$lib/stub-data.js';

describe('FilterPanel (UI-02)', () => {
  it('renders folder filter input', () => {
    render(FilterPanel, { props: { results: STUB_RESULTS, onFilter: () => {} } });
    expect(screen.getByLabelText(/folder/i)).toBeInTheDocument();
  });

  it('renders file type filter select', () => {
    render(FilterPanel, { props: { results: STUB_RESULTS, onFilter: () => {} } });
    expect(screen.getByLabelText(/file type/i)).toBeInTheDocument();
  });

  it('renders date range inputs', () => {
    render(FilterPanel, { props: { results: STUB_RESULTS, onFilter: () => {} } });
    expect(screen.getByLabelText(/from/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/to/i)).toBeInTheDocument();
  });

  it('calls onFilter with narrowed results when folder filter applied', async () => {
    let filtered: typeof STUB_RESULTS = [];
    render(FilterPanel, { props: { results: STUB_RESULTS, onFilter: (r: typeof STUB_RESULTS) => { filtered = r; } } });
    const folderInput = screen.getByLabelText(/folder/i);
    await fireEvent.input(folderInput, { target: { value: 'D:/Photos' } });
    expect(filtered.length).toBeLessThan(STUB_RESULTS.length);
    expect(filtered.every(r => r.path.startsWith('D:/Photos'))).toBe(true);
  });
});
