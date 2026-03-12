import { render, screen } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import AnswerPanel from '$lib/components/AnswerPanel.svelte';

// Mock EventSource — JSDOM does not provide it
class MockEventSource {
  url: string;
  listeners: Record<string, ((e: MessageEvent) => void)[]> = {};
  onerror: (() => void) | null = null;
  CONNECTING = 0; OPEN = 1; CLOSED = 2;
  readyState = 1;

  constructor(url: string) { this.url = url; }

  addEventListener(type: string, handler: (e: MessageEvent) => void) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(handler);
  }

  dispatchEvent(type: string, data: string) {
    const handlers = this.listeners[type] ?? [];
    const event = new MessageEvent(type, { data });
    handlers.forEach(h => h(event));
  }

  close() { this.readyState = 2; }
}

let mockES: MockEventSource;

vi.mock('$lib/api.js', () => ({
  streamAnswer: vi.fn((_q: string, _p: string) => {
    mockES = new MockEventSource(`/api/search/stream?q=${_q}&perspective=${_p}`);
    return mockES;
  }),
}));

describe('AnswerPanel (UI-04)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders the answer container', () => {
    render(AnswerPanel, { props: { query: '', perspective: 'a' } });
    expect(screen.getByTestId('answer-panel')).toBeInTheDocument();
  });

  it('shows no text when query is empty', () => {
    render(AnswerPanel, { props: { query: '', perspective: 'a' } });
    const panel = screen.getByTestId('answer-panel');
    expect(panel.textContent!.trim()).toBe('');
  });

  it('renders with query and perspective props', () => {
    render(AnswerPanel, { props: { query: 'test query', perspective: 'a' } });
    expect(screen.getByTestId('answer-panel')).toBeInTheDocument();
  });

  it('renders with perspective b', () => {
    render(AnswerPanel, { props: { query: 'test query', perspective: 'b' } });
    expect(screen.getByTestId('answer-panel')).toBeInTheDocument();
  });
});
