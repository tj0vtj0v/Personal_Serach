import { describe, it } from 'vitest';

describe.skip('DirectoryManager (UI-04, UI-05) — Wave 0 stubs', () => {
  it('UI-04: renders list of sources fetched from GET /api/admin/sources', () => {
    // DirectoryManager page fetches GET /api/admin/sources on mount.
    // Each source renders with its path and an index-trigger button.
    // Stub: implement in plan 13-07.
  });

  it('UI-05: index trigger button calls POST /api/index/run/{source_id} and shows progress', () => {
    // Clicking "Index Now" sends POST /api/index/run/{source_id}.
    // Component polls GET /api/index/status and updates progress indicator.
    // Stub: implement in plan 13-07.
  });
});
