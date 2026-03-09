import { render, screen, fireEvent } from '@testing-library/svelte';
import { describe, it, expect, vi } from 'vitest';
import ResultCard from '$lib/components/ResultCard.svelte';
import { STUB_RESULTS } from '$lib/stub-data.js';

describe('ResultCard (UI-03, UI-05)', () => {
  it('renders filename and file path', () => {
    render(ResultCard, { props: { result: STUB_RESULTS[0] } });
    expect(screen.getByText('vacation-photo.jpg')).toBeInTheDocument();
    expect(screen.getByText('D:/Photos/2024/vacation-photo.jpg')).toBeInTheDocument();
  });

  it('renders img element when thumbnailUrl is present (UI-03)', () => {
    render(ResultCard, { props: { result: STUB_RESULTS[0] } });
    const img = screen.getByRole('img');
    expect(img).toBeInTheDocument();
    expect(img).toHaveAttribute('src', STUB_RESULTS[0].thumbnailUrl);
  });

  it('does not render img when thumbnailUrl is null (UI-03)', () => {
    render(ResultCard, { props: { result: STUB_RESULTS[1] } });
    expect(screen.queryByRole('img')).not.toBeInTheDocument();
  });

  it('has a copy button for the file path (UI-05)', () => {
    render(ResultCard, { props: { result: STUB_RESULTS[0] } });
    expect(screen.getByRole('button', { name: /copy/i })).toBeInTheDocument();
  });

  it('calls navigator.clipboard.writeText with the path on copy click (UI-05)', async () => {
    const writeMock = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText: writeMock },
      writable: true,
      configurable: true,
    });
    render(ResultCard, { props: { result: STUB_RESULTS[0] } });
    await fireEvent.click(screen.getByRole('button', { name: /copy/i }));
    expect(writeMock).toHaveBeenCalledWith('D:/Photos/2024/vacation-photo.jpg');
  });
});
