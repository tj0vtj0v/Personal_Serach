import { render, screen } from '@testing-library/svelte';
import { describe, it, expect, vi } from 'vitest';
import DualAnswerLayout from '$lib/components/DualAnswerLayout.svelte';

// Mock EventSource and api — AnswerPanel uses streamAnswer internally
vi.mock('$lib/api.js', () => ({
  streamAnswer: vi.fn((_q: string, _p: string) => ({
    addEventListener: vi.fn(),
    onerror: null,
    close: vi.fn(),
    readyState: 1,
  })),
}));

describe('DualAnswerLayout (UI-06)', () => {
  it('renders two distinct answer panels', () => {
    render(DualAnswerLayout, { props: { query: '' } });
    const panels = screen.getAllByTestId('answer-panel');
    expect(panels).toHaveLength(2);
  });

  it('renders AI Summary headings', () => {
    render(DualAnswerLayout, { props: { query: '' } });
    expect(screen.getByText(/ai summary$/i)).toBeInTheDocument();
    expect(screen.getByText(/ai summary \(alt\)/i)).toBeInTheDocument();
  });
});
