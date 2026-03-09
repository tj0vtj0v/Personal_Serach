import { render, screen } from '@testing-library/svelte';
import { describe, it, expect, vi } from 'vitest';
import AnswerPanel from '$lib/components/AnswerPanel.svelte';

describe('AnswerPanel (UI-04)', () => {
  it('renders the answer container', () => {
    render(AnswerPanel, { props: { stubText: 'Hello world', active: false } });
    expect(screen.getByTestId('answer-panel')).toBeInTheDocument();
  });

  it('shows no text when not active', () => {
    render(AnswerPanel, { props: { stubText: 'Hello world', active: false } });
    expect(screen.queryByText(/Hello/)).not.toBeInTheDocument();
  });

  it('starts accumulating text when active becomes true', async () => {
    vi.useFakeTimers();
    render(AnswerPanel, { props: { stubText: 'Hi', active: true } });
    await vi.advanceTimersByTimeAsync(100);
    // After 100ms at 20ms/char, at least 4 chars should appear
    const panel = screen.getByTestId('answer-panel');
    expect(panel.textContent!.length).toBeGreaterThan(0);
    vi.useRealTimers();
  });
});
