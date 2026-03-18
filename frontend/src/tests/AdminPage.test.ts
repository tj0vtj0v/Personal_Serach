import { describe, it, expect, vi, beforeEach } from 'vitest';

// Wave 0 stubs — implementation pending in Task 2
describe.skip('AdminPage', () => {
  beforeEach(() => {
    vi.mock('$lib/api.js', () => ({
      listUsers: vi.fn().mockResolvedValue([
        { id: 1, username: 'alice', is_admin: true, is_active: true },
      ]),
      listGroups: vi.fn().mockResolvedValue([
        { id: 1, name: 'editors' },
      ]),
      getSources: vi.fn().mockResolvedValue([
        { id: 1, path: '/data/docs', source_type: 'local', hostname: null, is_public: false },
      ]),
      createUser: vi.fn().mockResolvedValue({ id: 2, username: 'bob', is_admin: false, is_active: true }),
      patchUser: vi.fn().mockResolvedValue({ id: 1, username: 'alice', is_admin: true, is_active: false }),
      createGroup: vi.fn().mockResolvedValue({ id: 2, name: 'viewers' }),
      addGroupMember: vi.fn().mockResolvedValue(undefined),
      removeGroupMember: vi.fn().mockResolvedValue(undefined),
      patchSource: vi.fn().mockResolvedValue({ id: 1, path: '/data/docs', source_type: 'local', hostname: null, is_public: true }),
      listGrants: vi.fn().mockResolvedValue([]),
      createGrant: vi.fn().mockResolvedValue({ id: 1, source_id: 1, user_id: 1, group_id: null }),
      deleteGrant: vi.fn().mockResolvedValue(undefined),
    }));
  });

  it('renders Users, Groups, Sources tab buttons', async () => {
    // render AdminPage, expect three tab buttons visible
    expect(true).toBe(false); // force fail when unskipped
  });

  it('calls listUsers, listGroups, getSources on mount', async () => {
    expect(true).toBe(false);
  });

  it('create user form calls createUser and adds user to list', async () => {
    expect(true).toBe(false);
  });

  it('toggle is_public calls patchSource and updates source in list', async () => {
    expect(true).toBe(false);
  });
});
