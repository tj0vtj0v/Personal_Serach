import { render, screen, fireEvent, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';

vi.mock('$lib/api.js', () => ({
  getSources: vi.fn(),
  addSource: vi.fn(),
  deleteSource: vi.fn(),
  triggerIndex: vi.fn(),
  getIndexStatus: vi.fn(),
}));

import { getSources, addSource, deleteSource, triggerIndex, getIndexStatus } from '$lib/api.js';
import DirectoryManager from '../routes/directories/+page.svelte';

describe('DirectoryManager (UI-04, UI-05)', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (getSources as ReturnType<typeof vi.fn>).mockResolvedValue([
      { id: 1, path: 'D:/docs', source_type: 'local', hostname: 'MYPC', is_public: false },
      { id: 2, path: 'D:/photos', source_type: 'local', hostname: 'MYPC', is_public: true },
    ]);
    (getIndexStatus as ReturnType<typeof vi.fn>).mockResolvedValue([
      { source_id: 1, status: 'idle', last_run: null, files_indexed: 10, errors: [] },
    ]);
    (triggerIndex as ReturnType<typeof vi.fn>).mockResolvedValue(undefined);
    (addSource as ReturnType<typeof vi.fn>).mockResolvedValue(
      { id: 3, path: 'D:/new', source_type: 'local', hostname: null, is_public: false }
    );
    (deleteSource as ReturnType<typeof vi.fn>).mockResolvedValue(undefined);
  });

  it('UI-04a: renders list of sources fetched from getSources()', async () => {
    render(DirectoryManager);
    await waitFor(() => {
      expect(screen.getByText('D:/docs')).toBeInTheDocument();
      expect(screen.getByText('D:/photos')).toBeInTheDocument();
    });
  });

  it('UI-04b: Add Source form calls addSource() and new source appears in list', async () => {
    render(DirectoryManager);
    await waitFor(() => screen.getByTestId('add-path-input'));
    await fireEvent.input(screen.getByTestId('add-path-input'), { target: { value: 'D:/new' } });
    await fireEvent.click(screen.getByTestId('add-source-btn'));
    await waitFor(() => {
      expect(addSource).toHaveBeenCalledWith('D:/new', 'local');
      expect(screen.getByText('D:/new')).toBeInTheDocument();
    });
  });

  it('UI-04c: Remove button calls deleteSource() and source disappears from list', async () => {
    render(DirectoryManager);
    await waitFor(() => screen.getByTestId('remove-1'));
    await fireEvent.click(screen.getByTestId('remove-1'));
    await waitFor(() => {
      expect(deleteSource).toHaveBeenCalledWith(1);
      expect(screen.queryByText('D:/docs')).not.toBeInTheDocument();
    });
  });

  it('UI-05: Index Now button calls triggerIndex with correct source_id', async () => {
    render(DirectoryManager);
    await waitFor(() => screen.getByTestId('trigger-1'));
    await fireEvent.click(screen.getByTestId('trigger-1'));
    expect(triggerIndex).toHaveBeenCalledWith(1);
  });
});
