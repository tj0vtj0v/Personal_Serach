import { render, screen, fireEvent, waitFor } from '@testing-library/svelte';
import { describe, it, expect, vi, beforeEach } from 'vitest';

vi.mock('$lib/api.js', () => ({
  listUsers: vi.fn(),
  listGroups: vi.fn(),
  getSources: vi.fn(),
  createUser: vi.fn(),
  patchUser: vi.fn(),
  createGroup: vi.fn(),
  addGroupMember: vi.fn(),
  removeGroupMember: vi.fn(),
  patchSource: vi.fn(),
  listGrants: vi.fn(),
  createGrant: vi.fn(),
  deleteGrant: vi.fn(),
}));

vi.mock('$app/navigation', () => ({
  goto: vi.fn(),
}));

import {
  listUsers, listGroups, getSources,
  createUser, patchSource,
} from '$lib/api.js';
import AdminPage from '../routes/admin/+page.svelte';

const mockData = {
  user: { username: 'alice', is_admin: true },
};

describe('AdminPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    (listUsers as ReturnType<typeof vi.fn>).mockResolvedValue([
      { id: 1, username: 'alice', is_admin: true, is_active: true },
    ]);
    (listGroups as ReturnType<typeof vi.fn>).mockResolvedValue([
      { id: 1, name: 'editors' },
    ]);
    (getSources as ReturnType<typeof vi.fn>).mockResolvedValue([
      { id: 1, path: '/data/docs', source_type: 'local', hostname: null, is_public: false },
    ]);
    (createUser as ReturnType<typeof vi.fn>).mockResolvedValue({
      id: 2, username: 'bob', is_admin: false, is_active: true,
    });
    (patchSource as ReturnType<typeof vi.fn>).mockResolvedValue({
      id: 1, path: '/data/docs', source_type: 'local', hostname: null, is_public: true,
    });
  });

  it('renders Users, Groups, Sources tab buttons', async () => {
    render(AdminPage, { props: { data: mockData } });
    await waitFor(() => {
      expect(screen.getByTestId('tab-users')).toBeInTheDocument();
      expect(screen.getByTestId('tab-groups')).toBeInTheDocument();
      expect(screen.getByTestId('tab-sources')).toBeInTheDocument();
    });
  });

  it('calls listUsers, listGroups, getSources on mount', async () => {
    render(AdminPage, { props: { data: mockData } });
    await waitFor(() => {
      expect(listUsers).toHaveBeenCalledOnce();
      expect(listGroups).toHaveBeenCalledOnce();
      expect(getSources).toHaveBeenCalledOnce();
    });
  });

  it('create user form calls createUser and adds user to list', async () => {
    render(AdminPage, { props: { data: mockData } });
    await waitFor(() => screen.getByTestId('new-username'));

    await fireEvent.input(screen.getByTestId('new-username'), { target: { value: 'bob' } });
    await fireEvent.input(screen.getByTestId('new-password'), { target: { value: 'pw123' } });
    await fireEvent.click(screen.getByTestId('create-user-btn'));

    await waitFor(() => {
      expect(createUser).toHaveBeenCalledWith('bob', 'pw123', false);
      expect(screen.getByText('bob')).toBeInTheDocument();
    });
  });

  it('toggle is_public calls patchSource and updates source in list', async () => {
    render(AdminPage, { props: { data: mockData } });

    // Switch to sources tab
    await waitFor(() => screen.getByTestId('tab-sources'));
    await fireEvent.click(screen.getByTestId('tab-sources'));

    await waitFor(() => screen.getByTestId('toggle-public-1'));
    await fireEvent.click(screen.getByTestId('toggle-public-1'));

    await waitFor(() => {
      expect(patchSource).toHaveBeenCalledWith(1, { is_public: true });
      // After update, source is_public becomes true so button label changes
      expect(screen.getByTestId('toggle-public-1')).toHaveTextContent('Make Private');
    });
  });
});
