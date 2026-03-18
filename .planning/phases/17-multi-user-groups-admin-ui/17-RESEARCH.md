# Phase 17: Multi-User Groups & Admin UI - Research

**Researched:** 2026-03-18
**Domain:** FastAPI admin API extensions + SvelteKit admin page with full CRUD
**Confidence:** HIGH

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| USER-02 | Admin can mark a source as public (visible to all authenticated users) or restrict it to specific users or groups | `PATCH /admin/sources/{id}` already exists with `is_public` flag; missing: `DELETE /admin/sources/{id}/grants/{grant_id}` to revoke individual grants; `GET /admin/sources/{id}/grants` to list grants on a source |
| USER-03 | Visibility enforcement is applied at the query layer via Qdrant payload filtering (not per-user collections) | `PermissionFilteredQuery` is already fully implemented in `backend/app/auth/permissions.py` and wired to all three search endpoints (text, image, face). No new backend logic needed — only need `patch_source` `is_public` toggle to work correctly, which it does |
| UI-07 | Admin can manage users, groups, and source visibility from the admin page | Requires a new SvelteKit route `/admin` with three tabbed sections: Users, Groups, Sources. The admin page must expose all admin CRUD that currently exists only as raw API calls |

</phase_requirements>

---

## Summary

Phase 17 is primarily a frontend-heavy phase. The backend enforcement infrastructure (PermissionFilteredQuery, Qdrant payload filtering, source grant schema) was built in Phase 10 and has been correctly wired to all search endpoints since Phase 13. The Qdrant-layer filtering via `MatchAny(source_ids)` inside each `Prefetch` already satisfies USER-03 at query time for text, image, and face search.

What Phase 17 must build is:
1. Two missing backend API endpoints: `GET /admin/sources/{id}/grants` (list existing grants on a source) and `DELETE /admin/sources/{id}/grants/{grant_id}` (revoke a grant). Without these, the frontend has no way to display or remove existing grants.
2. A new `/admin` SvelteKit page providing full CRUD for users, groups, and source visibility assignments. The Directories page is the structural template — it already demonstrates the `onMount` + polling + modal pattern this project uses.

No new ORM models, no new Alembic migrations, no changes to the query layer are needed. The `Source.is_public` column and `SourceGrant` table already carry all required data.

**Primary recommendation:** Build the two missing backend endpoints first, then build the `/admin` page as a single three-panel Svelte page (Users | Groups | Sources) following the exact patterns from `/directories`.

---

## Standard Stack

### Core (already in project — no new installs)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| FastAPI | existing | REST endpoints for grant list/delete | All admin endpoints live here |
| SQLAlchemy | existing | ORM queries for SourceGrant, User, Group | Already used in admin router |
| SvelteKit | existing | Frontend `/admin` page | All other pages use this |
| Tailwind CSS (via `@tailwindcss/vite`) | existing | Styling | Every page uses the same `bg-slate-950` palette |
| `@testing-library/svelte` + Vitest | existing | Frontend component tests | `src/tests/*.test.ts` pattern |
| pytest + Starlette TestClient | existing | Backend router tests | `tests/admin/test_admin_router.py` pattern |

### No New Dependencies
This phase requires zero new packages. All backend and frontend dependencies are already installed.

---

## Architecture Patterns

### Recommended Project Structure

No new directories needed. Files slot into existing locations:

```
backend/
├── app/routers/admin.py         # Add 2 new endpoints (list grants, delete grant)
└── tests/admin/
    └── test_admin_router.py     # Extend with tests for USER-02 (grant endpoints)

frontend/src/
├── routes/admin/
│   └── +page.svelte             # New admin UI page (UI-07)
├── tests/
│   └── AdminPage.test.ts        # Vitest frontend tests
└── lib/
    ├── api.ts                   # Add new admin API helpers
    └── types.ts                 # Add GroupResponse, UserResponse, GrantResponse types
```

### Pattern 1: Admin Router Extension (missing grant endpoints)

**What:** Two new endpoints added to the existing `admin.py` router.
**When to use:** Anytime the frontend needs to display or remove existing grants on a source.

Missing endpoint 1 — list grants on a source:
```python
# Source: backend/app/routers/admin.py (existing pattern)
@router.get("/sources/{source_id}/grants", response_model=list[GrantResponse])
def list_grants(
    source_id: int,
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> list[SourceGrant]:
    source = session.get(Source, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found")
    return list(
        session.execute(select(SourceGrant).where(SourceGrant.source_id == source_id))
        .scalars().all()
    )
```

Missing endpoint 2 — delete a specific grant:
```python
@router.delete("/sources/{source_id}/grants/{grant_id}", status_code=204)
def delete_grant(
    source_id: int,
    grant_id: int,
    _admin: Annotated[User, Depends(require_admin)],
    session: Annotated[Session, Depends(get_session)],
) -> None:
    grant = session.get(SourceGrant, grant_id)
    if grant is None or grant.source_id != source_id:
        raise HTTPException(status_code=404, detail="Grant not found")
    session.delete(grant)
    session.commit()
```

Also needed — `PATCH /admin/sources/{id}` currently only accepts `is_public` as a query parameter (not a request body field). This is an existing quirk. The frontend must pass it as `?is_public=true` or the endpoint body must be fixed to accept a Pydantic model. Prefer fixing to a request body for consistency:

```python
class PatchSourceRequest(BaseModel):
    is_public: bool | None = None

@router.patch("/sources/{source_id}", response_model=SourceResponse)
def patch_source(
    source_id: int,
    body: PatchSourceRequest,
    ...
```

### Pattern 2: SvelteKit Admin Page

**What:** A single `+page.svelte` at `/admin` with three UI sections (tabs or accordion): Users, Groups, Sources.
**When to use:** Always — all admin management is concentrated in this single page.

The `/directories` page (`frontend/src/routes/directories/+page.svelte`) is the direct template. Key patterns to copy:
- `let sources = $state<SourceInfo[]>([])` — reactive state arrays for each entity type
- `onMount(async () => { ... })` — load all data on mount
- Error display pattern: `let loadError = $state('')` with conditional `<p class="text-red-400">`
- Modal pattern: `let modalTarget = $state<Entity | null>(null)` — null closes, non-null opens
- Button disabled pattern: `disabled={saving || !requiredField.trim()}`
- All API calls wrapped in `try/catch` updating local error state

Admin page requires three data loads on mount: `GET /api/admin/users`, `GET /api/admin/groups`, `GET /api/admin/sources`. These can be parallelized with `Promise.all`.

Nav link for Admin page: add `<a href="/admin">Admin</a>` to `+layout.svelte`, but only show it when `data.user?.is_admin` is true (check `data.user` from layout server load — `is_admin` field must be added to the layout's returned user object).

**Layout server check:** The existing `+layout.server.ts` returns `{ user: locals.user }`. The `locals.user` comes from the auth middleware. Check whether `is_admin` is already included in the user object passed to `locals`. If not, add it.

### Pattern 3: Svelte 5 Runes ($state, $props)

**What:** This project uses Svelte 5 with runes — `$state()`, `$props()`, `$derived()`. No `writable()` stores.
**Evidence:** All existing pages use `let x = $state(...)`.

```svelte
<!-- Correct Svelte 5 pattern (from existing pages) -->
let users = $state<UserResponse[]>([]);
let groups = $state<GroupResponse[]>([]);
let sources = $state<SourceInfo[]>([]);
let activeTab = $state<'users' | 'groups' | 'sources'>('users');
```

### Anti-Patterns to Avoid

- **Don't add new ORM models or migrations:** The schema has everything needed (`Source.is_public`, `SourceGrant`, `User`, `Group`, `UserGroup`).
- **Don't change PermissionFilteredQuery:** It already correctly handles `is_public`, direct grants, and group grants. USER-03 is already met.
- **Don't use Svelte 4 stores (`writable`):** Project uses Svelte 5 runes exclusively.
- **Don't pass `is_public` as a query param:** Fix `patch_source` to accept a Pydantic body, matching all other PATCH endpoints.
- **Don't create a separate admin API router file:** Extend the existing `backend/app/routers/admin.py`.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Permission enforcement at query time | Custom filter middleware | Existing `PermissionFilteredQuery` | Already wired to all three search routers |
| Admin auth check | Custom decorator | `require_admin` Depends in admin router | Already in `app.auth.dependencies` |
| User/group/source DB schema | New ORM models | Existing `User`, `Group`, `UserGroup`, `Source`, `SourceGrant` | Phase 10 built this |
| Grant revocation logic | Custom | `DELETE /admin/sources/{id}/grants/{id}` + `session.delete()` | Simple ORM delete |

---

## Common Pitfalls

### Pitfall 1: `patch_source` accepts `is_public` as query param, not body
**What goes wrong:** Calling `PATCH /admin/sources/1` with `{"is_public": true}` body returns 422 — FastAPI ignores the body and requires `?is_public=true` in the URL.
**Why it happens:** The current implementation uses `is_public: bool` as a path/query parameter directly in the function signature rather than a Pydantic body model.
**How to avoid:** Add a `PatchSourceRequest` Pydantic model and change the signature to accept it as `body: PatchSourceRequest`. Update the frontend API call accordingly.
**Warning signs:** 422 Unprocessable Entity when calling `PATCH /admin/sources/{id}` from the frontend.

### Pitfall 2: `data.user.is_admin` not available in layout
**What goes wrong:** Admin nav link shows for all users, or is never shown.
**Why it happens:** `+layout.server.ts` returns `{ user: locals.user }` but `locals.user` may be the full ORM `User` object or a stripped-down object. Need to verify `is_admin` is part of the serialized user.
**How to avoid:** In `+layout.server.ts`, explicitly return `{ user: locals.user ? { username: locals.user.username, is_admin: locals.user.is_admin } : null }`. Check existing `data.user` usage in `+layout.svelte`.
**Warning signs:** TypeScript error on `data.user.is_admin` or admin link always hidden/shown regardless of role.

### Pitfall 3: No DELETE endpoint for grants causes stale UI
**What goes wrong:** Admin can add grants (POST) but cannot remove them from the UI. The source remains accessible to revoked users until DB is manually edited.
**Why it happens:** Phase 10 built POST grant creation but not DELETE grant revocation. The Directories page only uses POST.
**How to avoid:** `DELETE /admin/sources/{source_id}/grants/{grant_id}` MUST be built in this phase and wired into the frontend grants panel.

### Pitfall 4: Forgetting to show grants in source panel
**What goes wrong:** Admin toggles `is_public` or adds grants but has no visibility into what grants exist on a source.
**Why it happens:** `GET /admin/sources` returns source metadata but not its grants. Grants need a separate fetch.
**How to avoid:** Build `GET /admin/sources/{id}/grants` endpoint. In the frontend, load grants per source when the source panel is expanded (lazy load on click, not on mount for all sources).

### Pitfall 5: StaticPool missing in new admin test fixtures
**What goes wrong:** In-memory SQLite tests see empty DB on second query — `SourceGrant` rows added in one connection are invisible in another.
**Why it happens:** SQLite in-memory creates a fresh DB per connection without `StaticPool`.
**How to avoid:** Copy `StaticPool` fixture pattern exactly from `tests/admin/test_admin_router.py`. Add `PRAGMA foreign_keys=ON` listener for FK constraint enforcement.

### Pitfall 6: `GrantResponse` missing `user_id`/`group_id` display labels
**What goes wrong:** Grant list shows IDs but admin cannot tell which user/group each grant belongs to.
**Why it happens:** `GrantResponse` only has `user_id` and `group_id` integers with no names.
**How to avoid:** Either extend `GrantResponse` with `user_username: str | None` and `group_name: str | None` via a joined query, OR have the frontend resolve IDs against the already-loaded users/groups lists.

---

## Code Examples

### API helpers to add to `frontend/src/lib/api.ts`

```typescript
// Source: project convention — api.ts pattern

export async function listUsers(): Promise<UserResponse[]> {
  const res = await fetch('/api/admin/users');
  if (!res.ok) throw new Error(`List users failed: ${res.status}`);
  return res.json();
}

export async function createUser(username: string, password: string, is_admin: boolean): Promise<UserResponse> {
  const res = await fetch('/api/admin/users', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password, is_admin }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function patchUser(userId: number, patch: { is_active?: boolean; is_admin?: boolean }): Promise<UserResponse> {
  const res = await fetch(`/api/admin/users/${userId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function listGroups(): Promise<GroupResponse[]> {
  const res = await fetch('/api/admin/groups');
  if (!res.ok) throw new Error(`List groups failed: ${res.status}`);
  return res.json();
}

export async function createGroup(name: string): Promise<GroupResponse> {
  const res = await fetch('/api/admin/groups', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function addGroupMember(groupId: number, user_id: number): Promise<void> {
  const res = await fetch(`/api/admin/groups/${groupId}/members`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ user_id }),
  });
  if (!res.ok) throw new Error(await res.text());
}

export async function removeGroupMember(groupId: number, userId: number): Promise<void> {
  const res = await fetch(`/api/admin/groups/${groupId}/members/${userId}`, { method: 'DELETE' });
  if (!res.ok) throw new Error(await res.text());
}

export async function patchSource(sourceId: number, patch: { is_public?: boolean }): Promise<SourceInfo> {
  const res = await fetch(`/api/admin/sources/${sourceId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function listGrants(sourceId: number): Promise<GrantResponse[]> {
  const res = await fetch(`/api/admin/sources/${sourceId}/grants`);
  if (!res.ok) throw new Error(`List grants failed: ${res.status}`);
  return res.json();
}

export async function createGrant(sourceId: number, body: { user_id?: number; group_id?: number }): Promise<GrantResponse> {
  const res = await fetch(`/api/admin/sources/${sourceId}/grants`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function deleteGrant(sourceId: number, grantId: number): Promise<void> {
  const res = await fetch(`/api/admin/sources/${sourceId}/grants/${grantId}`, { method: 'DELETE' });
  if (!res.ok) throw new Error(await res.text());
}
```

### Types to add to `frontend/src/lib/types.ts`

```typescript
// Source: project convention — types.ts pattern (snake_case field names)

export interface UserResponse {
  id: number;
  username: string;
  is_admin: boolean;
  is_active: boolean;
}

export interface GroupResponse {
  id: number;
  name: string;
}

export interface GrantResponse {
  id: number;
  source_id: number;
  user_id: number | null;
  group_id: number | null;
}
```

### Backend test fixture for new grant endpoints (pytest pattern)

```python
# Source: tests/admin/test_admin_router.py — established fixture pattern

def test_list_grants(admin_client):
    """GET /api/admin/sources/{id}/grants returns grants for that source."""
    client, TestSession = admin_client
    # Create source with a grant
    resp = client.post("/api/admin/sources", json={"path": "/data/shared", "is_public": False})
    source_id = resp.json()["id"]
    user_resp = client.post("/api/admin/users", json={"username": "grantee", "password": "pw"})
    user_id = user_resp.json()["id"]
    client.post(f"/api/admin/sources/{source_id}/grants", json={"user_id": user_id})

    resp = client.get(f"/api/admin/sources/{source_id}/grants")
    assert resp.status_code == 200
    grants = resp.json()
    assert len(grants) == 1
    assert grants[0]["user_id"] == user_id


def test_delete_grant(admin_client):
    """DELETE /api/admin/sources/{id}/grants/{grant_id} removes a grant."""
    client, _ = admin_client
    resp = client.post("/api/admin/sources", json={"path": "/data/priv", "is_public": False})
    source_id = resp.json()["id"]
    user_resp = client.post("/api/admin/users", json={"username": "todel", "password": "pw"})
    user_id = user_resp.json()["id"]
    grant_resp = client.post(f"/api/admin/sources/{source_id}/grants", json={"user_id": user_id})
    grant_id = grant_resp.json()["id"]

    resp = client.delete(f"/api/admin/sources/{source_id}/grants/{grant_id}")
    assert resp.status_code == 204

    resp = client.get(f"/api/admin/sources/{source_id}/grants")
    assert resp.json() == []
```

---

## What Already Exists (Do NOT Rebuild)

This is critical for the planner — significant infrastructure is complete:

| Capability | Where It Lives | Status |
|------------|----------------|--------|
| Source `is_public` toggle via API | `PATCH /admin/sources/{id}` in `admin.py` | EXISTS (fix query-param → body) |
| Grant creation | `POST /admin/sources/{id}/grants` | EXISTS, works |
| User CRUD (create, list, patch) | `admin.py` | EXISTS, complete |
| Group CRUD (create, list, add member, remove member) | `admin.py` | EXISTS, complete |
| Permission enforcement at query time | `PermissionFilteredQuery` + Qdrant filter | EXISTS, fully wired |
| `Source.is_public` ORM field | `models.py` | EXISTS |
| `SourceGrant` ORM model | `models.py` | EXISTS |
| Admin auth guard (`require_admin`) | `auth/dependencies.py` | EXISTS |

**What is genuinely missing:**
1. `GET /admin/sources/{id}/grants` — list grants on a source
2. `DELETE /admin/sources/{id}/grants/{grant_id}` — revoke a grant
3. Fix `PATCH /admin/sources/{id}` to accept body instead of query param
4. The entire `/admin` SvelteKit page

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest (backend), Vitest (frontend) |
| Config file | `backend/pytest.ini` or `pyproject.toml`; `frontend/vite.config.ts` (test section) |
| Quick run command (backend) | `cd backend && pytest tests/admin/ -x -q` |
| Quick run command (frontend) | `cd frontend && npx vitest run src/tests/` |
| Full suite command | `cd backend && pytest -x -q && cd ../frontend && npx vitest run` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| USER-02 | `GET /admin/sources/{id}/grants` lists grants | unit | `pytest tests/admin/test_admin_router.py::test_list_grants -x` | Wave 0 |
| USER-02 | `DELETE /admin/sources/{id}/grants/{id}` revokes grant | unit | `pytest tests/admin/test_admin_router.py::test_delete_grant -x` | Wave 0 |
| USER-02 | `PATCH /admin/sources/{id}` toggles `is_public` via body | unit | `pytest tests/admin/test_admin_router.py::test_patch_source_is_public -x` | Wave 0 |
| USER-03 | `PermissionFilteredQuery` excludes non-granted sources | unit | `pytest tests/auth/test_permissions.py -x` | EXISTS |
| USER-03 | Query endpoint returns only allowed sources | integration | `pytest tests/query/test_router.py -x` | EXISTS |
| UI-07 | Admin page renders Users/Groups/Sources tabs | component | `npx vitest run src/tests/AdminPage.test.ts` | Wave 0 |
| UI-07 | Admin page calls list users/groups/sources on mount | component | `npx vitest run src/tests/AdminPage.test.ts` | Wave 0 |
| UI-07 | Admin page can add user, shows in list | component | `npx vitest run src/tests/AdminPage.test.ts` | Wave 0 |
| UI-07 | Admin page can toggle source is_public | component | `npx vitest run src/tests/AdminPage.test.ts` | Wave 0 |
| UI-07 | Admin nav link hidden for non-admin users | component | `npx vitest run src/tests/AdminPage.test.ts` | Wave 0 |

### Sampling Rate
- **Per task commit:** `cd backend && pytest tests/admin/ -x -q`
- **Per wave merge:** `cd backend && pytest -x -q && cd ../frontend && npx vitest run`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `backend/tests/admin/test_admin_router.py` — extend with `test_list_grants`, `test_delete_grant`, `test_patch_source_is_public` (file exists, add new test functions)
- [ ] `frontend/src/tests/AdminPage.test.ts` — new file, covers UI-07

*(Existing test infrastructure covers USER-03 already)*

---

## Sources

### Primary (HIGH confidence)
- Direct code inspection: `backend/app/routers/admin.py` — verified all existing endpoints
- Direct code inspection: `backend/app/auth/permissions.py` — confirmed USER-03 is fully implemented
- Direct code inspection: `backend/app/db/models.py` — confirmed schema completeness
- Direct code inspection: `backend/app/query/service.py`, `image_router.py`, `face_router.py` — confirmed `PermissionFilteredQuery` wired to all search paths
- Direct code inspection: `frontend/src/routes/directories/+page.svelte` — reference template for admin page
- Direct code inspection: `frontend/src/lib/api.ts`, `types.ts` — established patterns to extend

### Secondary (MEDIUM confidence)
- Code inspection: `+layout.svelte` — `data.user` available in layout; `is_admin` field inclusion in `locals.user` should be verified at plan time by reading the auth middleware

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — no new dependencies; all libraries already in project
- Architecture: HIGH — patterns directly observed from existing phase implementations
- Pitfalls: HIGH — identified from actual code gaps (query param vs body for patch_source, missing grant endpoints) and established project conventions
- What's already built vs what's missing: HIGH — direct code inspection

**Research date:** 2026-03-18
**Valid until:** Stable (no external dependencies to expire)
