import { render, screen, fireEvent } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import ResultCard from '$lib/components/ResultCard.svelte';
import type { SearchResult } from '$lib/types.js';

vi.mock('$lib/api.js', () => ({
  openFolder: vi.fn().mockResolvedValue(undefined),
}));

const mockResult: SearchResult = {
  file_path: 'D:/Photos/2024/vacation-photo.jpg',
  filename: 'vacation-photo.jpg',
  snippet: 'A vacation photo from 2024',
  mime_type: 'image/jpeg',
  rerank_score: 0.9,
  source: 'local',
  thumbnailUrl: '/thumb/vacation-photo.jpg',
};

const mockResultNoThumb: SearchResult = {
  file_path: 'D:/Documents/report.pdf',
  filename: 'report.pdf',
  snippet: 'Annual report document',
  mime_type: 'application/pdf',
  rerank_score: 0.7,
  source: 'local',
};

describe('ResultCard (UI-01, UI-08, UI-09)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('renders filename and file path', () => {
    render(ResultCard, { props: { result: mockResult } });
    expect(screen.getByText('vacation-photo.jpg')).toBeInTheDocument();
    expect(screen.getByText('D:/Photos/2024/vacation-photo.jpg')).toBeInTheDocument();
  });

  it('renders img element when thumbnailUrl is present', () => {
    render(ResultCard, { props: { result: mockResult } });
    const img = screen.getByRole('img');
    expect(img).toBeInTheDocument();
    expect(img).toHaveAttribute('src', mockResult.thumbnailUrl);
  });

  it('does not render img when thumbnailUrl is absent', () => {
    render(ResultCard, { props: { result: mockResultNoThumb } });
    expect(screen.queryByRole('img')).not.toBeInTheDocument();
  });

  it('has a copy button for the file path', () => {
    render(ResultCard, { props: { result: mockResult } });
    expect(screen.getByRole('button', { name: /copy/i })).toBeInTheDocument();
  });

  it('calls navigator.clipboard.writeText with file_path on copy click', async () => {
    const writeMock = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText: writeMock },
      writable: true,
      configurable: true,
    });
    render(ResultCard, { props: { result: mockResult } });
    await fireEvent.click(screen.getByRole('button', { name: /copy/i }));
    expect(writeMock).toHaveBeenCalledWith('D:/Photos/2024/vacation-photo.jpg');
  });

  it('has an Open Folder button', () => {
    render(ResultCard, { props: { result: mockResult } });
    expect(screen.getByRole('button', { name: /open folder/i })).toBeInTheDocument();
  });

  it('calls openFolder with file_path when Open Folder button clicked', async () => {
    const { openFolder } = await import('$lib/api.js');
    render(ResultCard, { props: { result: mockResult } });
    await fireEvent.click(screen.getByRole('button', { name: /open folder/i }));
    expect(openFolder).toHaveBeenCalledWith('D:/Photos/2024/vacation-photo.jpg');
  });
});
