import { render, screen } from '@testing-library/svelte';
import { describe, it, expect } from 'vitest';
import DualAnswerLayout from '$lib/components/DualAnswerLayout.svelte';

describe('DualAnswerLayout (UI-06)', () => {
  it('renders two distinct answer panels', () => {
    render(DualAnswerLayout, { props: { active: false } });
    const panels = screen.getAllByTestId('answer-panel');
    expect(panels).toHaveLength(2);
  });

  it('renders AI Summary headings', () => {
    render(DualAnswerLayout, { props: { active: false } });
    expect(screen.getByText(/ai summary$/i)).toBeInTheDocument();
    expect(screen.getByText(/ai summary \(alt\)/i)).toBeInTheDocument();
  });
});
