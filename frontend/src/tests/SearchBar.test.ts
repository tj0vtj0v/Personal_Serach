import { render, screen, fireEvent } from '@testing-library/svelte';
import { describe, it, expect } from 'vitest';
import SearchBar from '$lib/components/SearchBar.svelte';

describe('SearchBar (UI-01)', () => {
  it('renders a search input', () => {
    render(SearchBar, { props: { onSearch: () => {} } });
    expect(screen.getByRole('searchbox')).toBeInTheDocument();
  });

  it('renders a submit button', () => {
    render(SearchBar, { props: { onSearch: () => {} } });
    expect(screen.getByRole('button', { name: /search/i })).toBeInTheDocument();
  });

  it('calls onSearch prop with query value on form submit', async () => {
    let captured = '';
    render(SearchBar, { props: { onSearch: (q: string) => { captured = q; } } });
    const input = screen.getByRole('searchbox');
    await fireEvent.input(input, { target: { value: 'beach photos' } });
    await fireEvent.submit(input.closest('form')!);
    expect(captured).toBe('beach photos');
  });
});
