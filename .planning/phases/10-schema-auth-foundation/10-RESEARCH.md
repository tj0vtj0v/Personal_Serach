# Phase 10: Schema & Auth Foundation - Research

**Researched:** 2026-03-11
**Domain:** SQLAlchemy/Alembic schema migration, Argon2id password hashing, FastAPI multi-user auth with RBAC foundations
**Confidence:** HIGH

## Summary

Phase 10 is the pivot from a single-user env-var-authenticated system to a proper multi-user, DB-backed auth system. It lays the schema foundation that every subsequent v2.0 phase depends on: `users`, `groups`, `user_groups`, `sources`, and `source_groups` tables, plus new columns on `files`. The existing infrastructure is nearly everything that's needed — the project already has `pwdlib[argon2]` installed (v0.3.0), `alembic` (v1.18.4), SQLAlchemy 2.0, and a working migration chain with `render_as_batch=True` for SQLite ALTER support. The auth module already has `password.py` using `pwdlib.PasswordHash.recommended()` which produces Argon2id hashes.

The work is well-scoped: write one Alembic migration (revision 0002) that adds the new tables and columns, add `User`/`Group`/`Source` ORM models, replace the env-var login check in `routers/auth.py` with a DB lookup + `verify_password()`, add admin CRUD endpoints for users/groups/sources, wire `get_current_user` to return a `User` object with role information, and enforce source-scoped access at the query layer via a `PermissionFilteredQuery` base. The existing JWT cookie mechanism, `SessionLocal`, and all test infrastructure remain unchanged.

The most important architectural decision is to build `PermissionFilteredQuery` as a reusable dependency in Phase 10 — this class adds a `source_id IN (...)` filter to every search query based on the authenticated user's source grants. STATE.md explicitly requires this: "PermissionFilteredQuery base class must be built in Phase 10 — never rely on per-endpoint callouts."

**Primary recommendation:** Extend existing Alembic migration chain (0002), add ORM models to `app/db/models.py`, replace env-var login with DB lookup using existing `verify_password()`, add admin router, and build `PermissionFilteredQuery` dependency — all within the established project patterns.

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| FOUND-01 | DB schema migration adding sources, users, groups, user_groups, source_groups, faces, embedding_model_versions tables plus new columns on files and chunks | Alembic 0002 migration using `op.create_table` / `op.add_column` with `render_as_batch=True` (already configured in env.py); SQLAlchemy 2.0 Mapped column patterns already in use |
| FOUND-02 | User can log in with DB-backed credentials verified with Argon2id (replacing single-user env var auth) | `pwdlib[argon2]` already installed; `password.py` with `PasswordHash.recommended()` already produces Argon2id hashes; `verify_password()` already exists — only the router lookup needs updating |
| FOUND-03 | Admin can create, edit, and deactivate user accounts via API | New `POST/PATCH /api/admin/users` endpoints; `is_active` boolean on User model gates login |
| FOUND-04 | Admin can create groups and assign users to groups via API | `groups` + `user_groups` tables; `POST /api/admin/groups` + `POST /api/admin/groups/{id}/members` |
| FOUND-05 | Admin can register source paths (local or SSH) and assign them to users or groups via API | `sources` + `source_groups` tables; `POST /api/admin/sources` + assignment endpoints |
| USER-01 | Search results filtered so each user only sees files from sources they have been explicitly granted access to | `PermissionFilteredQuery` dependency returning `source_id IN (...)` set for current user; `files.source_id` FK to sources table |
</phase_requirements>

## Standard Stack

### Core
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| alembic | 1.18.4 | Schema migrations | Already installed; `render_as_batch=True` in env.py handles SQLite ALTER TABLE |
| sqlalchemy | 2.0.40 | ORM + query building | Already installed; mapped_column style already in use throughout |
| pwdlib[argon2] | 0.3.0 | Argon2id password hashing | Already installed; `PasswordHash.recommended()` already produces argon2id hashes confirmed via runtime test |
| pyjwt | 2.11.0 | JWT token encode/decode | Already installed; existing jwt.py functions remain unchanged |
| fastapi | 0.135.x | Routing, dependency injection | Already installed; Depends() pattern for get_current_user already established |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pytest | 9.0.2 | Test runner | Already installed; in-memory SQLite conftest pattern already established |
| starlette TestClient | bundled with fastapi | HTTP test client | Already used in auth tests; same pattern for new admin endpoints |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| pwdlib[argon2] | passlib[argon2-cffi] | passlib is in maintenance mode; pwdlib is its modern successor, already installed |
| SQLite + Alembic | Postgres + pg-specific migrations | SQLite is the project standard; render_as_batch handles the ALTER TABLE limitations |
| Single admin role | Full RBAC with permissions table | Overkill for Phase 10; `is_admin` boolean on User is sufficient; full RBAC deferred to Phase 17 |

**Installation:**
```bash
# No new dependencies needed — all required libraries are already in backend/pyproject.toml
# Verify with:
uv run --directory backend python -c "import pwdlib, alembic, sqlalchemy; print('all present')"
```

## Architecture Patterns

### Recommended Project Structure (additions to existing)
```
backend/
├── alembic/versions/
│   ├── 0001_initial_schema.py     # existing
│   └── 0002_schema_auth_foundation.py  # NEW
├── app/
│   ├── db/
│   │   ├── models.py              # extend with User, Group, Source, junction tables
│   │   └── base.py                # unchanged
│   ├── auth/
│   │   ├── config.py              # remove auth_username/auth_password fields
│   │   ├── dependencies.py        # get_current_user returns User ORM object
│   │   ├── jwt.py                 # unchanged
│   │   └── password.py            # unchanged
│   └── routers/
│       ├── auth.py                # replace env-var check with DB lookup
│       └── admin.py               # NEW: user/group/source CRUD
├── tests/
│   ├── db/
│   │   └── test_models.py         # extend with new table assertions
│   └── admin/                     # NEW: admin endpoint tests
│       ├── __init__.py
│       └── test_admin_router.py
```

### Pattern 1: Alembic Migration for New Tables (SQLite batch mode)
**What:** Add new tables in a single revision. SQLite requires `render_as_batch=True` for any ALTER TABLE operation (adding columns to existing tables). New tables don't need batch mode, but `op.add_column` on existing tables does.
**When to use:** Every schema change after v1.0.
**Example:**
```python
# alembic/versions/0002_schema_auth_foundation.py
"""schema and auth foundation

Revision ID: 0002
Revises: 0001
Create Date: 2026-03-11
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    # --- New standalone tables ---
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("username", sa.String(255), unique=True, nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("is_admin", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_users_username", "users", ["username"])

    op.create_table(
        "groups",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(255), unique=True, nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )

    op.create_table(
        "user_groups",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("group_id", sa.Integer(), sa.ForeignKey("groups.id", ondelete="CASCADE"), nullable=False),
        sa.PrimaryKeyConstraint("user_id", "group_id"),
    )

    op.create_table(
        "sources",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("path", sa.Text(), unique=True, nullable=False),
        sa.Column("source_type", sa.String(50), nullable=False, server_default="local"),
        sa.Column("hostname", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_sources_path", "sources", ["path"])

    op.create_table(
        "source_grants",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("source_id", sa.Integer(), sa.ForeignKey("sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
        sa.Column("group_id", sa.Integer(), sa.ForeignKey("groups.id", ondelete="CASCADE"), nullable=True),
    )

    # --- Extend existing files table (requires batch mode for SQLite) ---
    with op.batch_alter_table("files") as batch_op:
        batch_op.add_column(sa.Column("source_id", sa.Integer(), sa.ForeignKey("sources.id"), nullable=True))
        batch_op.create_index("ix_files_source_id", ["source_id"])


def downgrade():
    with op.batch_alter_table("files") as batch_op:
        batch_op.drop_index("ix_files_source_id")
        batch_op.drop_column("source_id")
    op.drop_table("source_grants")
    op.drop_table("sources")
    op.drop_table("user_groups")
    op.drop_table("groups")
    op.drop_table("users")
```

### Pattern 2: DB-Backed Login Replacing Env-Var Check
**What:** The login endpoint queries the `users` table, checks `is_active`, and calls `verify_password()`. The JWT `sub` claim stores the username string (unchanged). `get_current_user` looks up the User row by username to return the full object.
**When to use:** All auth flows after Phase 10.
**Example:**
```python
# app/routers/auth.py (updated)
from app.db.base import get_session
from app.db.models import User
from app.auth.password import verify_password
from sqlalchemy.orm import Session
from sqlalchemy import select

@router.post("/login")
async def login(
    response: Response,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: Annotated[Session, Depends(get_session)],
) -> dict:
    user = session.execute(
        select(User).where(User.username == form_data.username)
    ).scalar_one_or_none()
    if not user or not user.is_active or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_access_token(user.username)
    response.set_cookie(key="access_token", value=token, httponly=True, samesite="lax", secure=False, max_age=auth_settings.jwt_ttl_minutes * 60)
    return {"ok": True}
```

### Pattern 3: get_current_user Returns Full User Object
**What:** Upgrade `get_current_user` dependency from returning a bare string to returning the `User` ORM row. Admin-only endpoints use a second `require_admin` dependency.
**When to use:** All protected endpoints in Phase 10 and beyond.
**Example:**
```python
# app/auth/dependencies.py (updated)
from app.db.models import User
from app.db.base import get_session
from sqlalchemy.orm import Session
from sqlalchemy import select

def get_current_user(
    access_token: Annotated[str | None, Cookie()] = None,
    session: Annotated[Session, Depends(get_session)] = None,
) -> User:
    if access_token is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = decode_access_token(access_token)
        username = payload.get("sub")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Token invalid or expired")
    user = session.execute(select(User).where(User.username == username)).scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    return user

def require_admin(current_user: Annotated[User, Depends(get_current_user)]) -> User:
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user
```

### Pattern 4: PermissionFilteredQuery
**What:** A FastAPI dependency that computes the set of `source_id` values the current user can access (via direct user grants OR group membership). Search endpoints inject this and add a `WHERE files.source_id IN (...)` filter. This is computed once per request, not per query call.
**When to use:** Every endpoint that returns file results (Phase 13+). Build the class now so it's ready.
**Example:**
```python
# app/auth/permissions.py (NEW)
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.db.models import Source, SourceGrant, UserGroup

class PermissionFilteredQuery:
    """Returns the set of source IDs the authenticated user may access."""

    def __init__(self, user: Annotated[User, Depends(get_current_user)], session: Annotated[Session, Depends(get_session)]):
        self._user = user
        self._session = session

    @property
    def allowed_source_ids(self) -> list[int]:
        # Direct user grants
        direct = self._session.execute(
            select(SourceGrant.source_id).where(SourceGrant.user_id == self._user.id)
        ).scalars().all()
        # Group-based grants
        group_ids = self._session.execute(
            select(UserGroup.group_id).where(UserGroup.user_id == self._user.id)
        ).scalars().all()
        group_based: list[int] = []
        if group_ids:
            group_based = self._session.execute(
                select(SourceGrant.source_id).where(SourceGrant.group_id.in_(group_ids))
            ).scalars().all()
        return list(set(direct) | set(group_based))
```

### Pattern 5: Admin CRUD Router
**What:** A separate `admin.py` router protected by `require_admin`. Implements CRUD for users, groups, sources, and their membership/grant assignments.
**When to use:** All admin management operations.
**Example:**
```python
# app/routers/admin.py (NEW)
from fastapi import APIRouter, Depends
from app.auth.dependencies import require_admin
from app.db.models import User

router = APIRouter(prefix="/admin", tags=["admin"])

@router.post("/users")
def create_user(body: CreateUserRequest, _admin: User = Depends(require_admin), session: Session = Depends(get_session)):
    hashed = get_password_hash(body.password)
    user = User(username=body.username, hashed_password=hashed, is_admin=body.is_admin)
    session.add(user)
    session.commit()
    return {"id": user.id, "username": user.username}
```

### Anti-Patterns to Avoid
- **Checking permissions inside search endpoint handlers:** Always use `PermissionFilteredQuery` as a FastAPI `Depends()` — never inline source-ID lookups in route functions. The STATE.md mandates this: "never rely on per-endpoint callouts."
- **Storing plaintext passwords:** The env-var `auth_password` was acceptable for single-user v1.0. For v2.0, every password must go through `get_password_hash()` before DB insertion.
- **Calling `Base.metadata.create_all` in production lifespan:** `main.py` currently calls `Base.metadata.create_all(bind=engine)`. This must be kept for test compat but Alembic must be the source of truth for production. Add a comment and ensure Docker entrypoint runs `alembic upgrade head` before the server starts.
- **Using `op.add_column` on SQLite tables outside batch context:** SQLite does not support `ALTER TABLE ADD COLUMN` with constraints outside of batch mode. Always wrap column changes in `with op.batch_alter_table("table_name") as batch_op:`.
- **JWT sub claim containing user ID instead of username:** The existing system uses username as sub. Maintain this for backward compatibility with existing tokens.
- **Removing `auth_username`/`auth_password` from AuthSettings without a migration plan:** The test suite patches these fields. Remove them from AuthSettings only after the DB-backed login is in place and the test fixtures are updated.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Argon2id hashing | Custom hash wrapper | `pwdlib.PasswordHash.recommended()` | Already installed, already proven in tests; handles salting, versioning, and memory parameters |
| SQLite ALTER TABLE for adding columns | Raw `ALTER TABLE` SQL | `op.batch_alter_table()` in Alembic | SQLite silently fails or errors on constrained column adds without batch mode |
| Per-request source ID computation | Inline SQL in each endpoint | `PermissionFilteredQuery` dependency | Single point of enforcement; prevents accidentally forgetting access control |
| Admin auth check | Manual `if not user.is_admin` in every route | `require_admin` FastAPI Depends | Composable, testable, consistent error codes |
| User creation with hashed password | Manual hash + insert | Service function `create_user(session, username, password, is_admin)` | Testable unit, reusable by admin router and any future init scripts |

**Key insight:** The entire auth infrastructure (pwdlib, jwt, cookie, TestClient fixtures) already exists. Phase 10 is about wiring it to the DB, not rebuilding it.

## Common Pitfalls

### Pitfall 1: SQLite ALTER TABLE Outside Batch Mode
**What goes wrong:** `op.add_column("files", ...)` fails with `OperationalError: Cannot add a column with a non-constant default` or similar SQLite limitation when adding a column with a foreign key or server_default to an existing table.
**Why it happens:** SQLite has severe ALTER TABLE restrictions — it cannot add columns with constraints, only plain nullable columns with no default.
**How to avoid:** Always use `with op.batch_alter_table("files") as batch_op:` for any change to an existing table. The env.py already has `render_as_batch=True` but explicit batch context is still required for column-level changes.
**Warning signs:** `sqlalchemy.exc.OperationalError` during `alembic upgrade head`.

### Pitfall 2: `Base.metadata.create_all` Skips New Tables in Tests if Models Not Imported
**What goes wrong:** New ORM models (`User`, `Group`, etc.) added to `models.py` don't appear in the in-memory test DB because `conftest.py` imports `Base` before the new models are registered.
**Why it happens:** SQLAlchemy `Base.metadata` only knows about classes that have been imported. The existing `conftest.py` imports `from app.db.models import Base` — as long as all models are in the same file, this works.
**How to avoid:** Keep all ORM models in `app/db/models.py` (the project's existing pattern). Don't split models into separate files in this phase.
**Warning signs:** `sqlalchemy.exc.OperationalError: no such table: users` in tests.

### Pitfall 3: `get_current_user` Dependency Change Breaks Existing Tests
**What goes wrong:** Upgrading `get_current_user` to return a `User` ORM object instead of a bare string breaks the `crawl.py` router and its tests which currently rely on `Annotated[str, Depends(get_current_user)]`.
**Why it happens:** Any router that injected `get_current_user` and used the result as a string will now receive a `User` object.
**How to avoid:** Update all call sites that use `get_current_user` in the same PR. The crawl router currently uses it only for authentication gating (not for data), so replacing `str` with `User` is safe — just update the type annotation.
**Warning signs:** `AttributeError: 'User' object has no attribute 'upper'` or similar string method calls on a User object.

### Pitfall 4: Admin Endpoint Accessible During Bootstrap (No Users Exist Yet)
**What goes wrong:** After running the migration on a fresh DB, there are no users. The admin endpoints require a valid JWT from a user who is `is_admin=True` — but no such user exists to log in with.
**Why it happens:** Chicken-and-egg: you need an admin to create users, but the admin user doesn't exist yet.
**How to avoid:** Provide an `alembic data migration` or a `POST /api/auth/bootstrap` endpoint (available only when the users table is empty) that creates the first admin user from environment variables (`ADMIN_USERNAME`, `ADMIN_PASSWORD`). Alternatively, a CLI script `uv run --directory backend python -m app.scripts.create_admin` works equally well.
**Warning signs:** 403 on all admin endpoints after fresh migration.

### Pitfall 5: `PermissionFilteredQuery.allowed_source_ids` Returns Empty List for New Users
**What goes wrong:** A newly created user with no source grants gets back zero results for every search query. This is *correct behavior* but can appear as a bug during testing.
**Why it happens:** By design — source access must be explicitly granted. An empty grant list means no sources are visible.
**How to avoid:** Document this in the admin UI (Phase 17) and in API responses. In tests, always create a source and a grant before testing search scoping.
**Warning signs:** "No results found" for every query after user creation — this is correct, not a bug.

### Pitfall 6: Alembic `down_revision` Chain Must Be Correct
**What goes wrong:** Writing `down_revision = None` in revision 0002 instead of `down_revision = "0001"` causes Alembic to treat it as a second root migration, resulting in `alembic upgrade head` applying only one branch.
**Why it happens:** Copy-paste from 0001 template without updating the chain pointer.
**How to avoid:** Always verify `down_revision` points to the previous revision ID. Run `alembic history` after creating the file to confirm the chain.
**Warning signs:** `alembic upgrade head` reports "Running upgrade  -> 0002" (showing None as start instead of 0001).

## Code Examples

Verified patterns from official sources and existing codebase:

### Argon2id Hash + Verify (existing pattern, already working)
```python
# Source: backend/app/auth/password.py (confirmed via runtime test — produces $argon2id$v=19$...)
from pwdlib import PasswordHash
_ph = PasswordHash.recommended()

hashed = _ph.hash("mysecretpassword")   # e.g. "$argon2id$v=19$m=65536,t=3,p=4$..."
is_valid = _ph.verify("mysecretpassword", hashed)  # True
```

### SQLAlchemy 2.0 ORM Models (existing style)
```python
# Source: backend/app/db/models.py (existing File model pattern)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import String, Integer, Boolean, DateTime, ForeignKey, Text
from datetime import datetime

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    is_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    groups: Mapped[list["Group"]] = relationship("Group", secondary="user_groups", back_populates="users")
```

### Alembic batch ALTER for existing table
```python
# Source: Alembic docs + confirmed in project env.py with render_as_batch=True
with op.batch_alter_table("files") as batch_op:
    batch_op.add_column(sa.Column("source_id", sa.Integer(), sa.ForeignKey("sources.id"), nullable=True))
    batch_op.create_index("ix_files_source_id", ["source_id"])
```

### In-memory test fixture pattern (existing project pattern)
```python
# Source: backend/tests/db/conftest.py (exact existing pattern to replicate for admin tests)
@pytest.fixture(scope="function")
def db_engine():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    @event.listens_for(engine, "connect")
    def set_pragmas(dbapi_conn, _):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()
```

### Schema Test Pattern (existing style to extend)
```python
# Source: backend/tests/db/test_models.py (existing pattern)
def test_users_table_schema(db_engine):
    inspector = sa_inspect(db_engine)
    cols = {c["name"] for c in inspector.get_columns("users")}
    assert {"id", "username", "hashed_password", "is_admin", "is_active", "created_at"}.issubset(cols)
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `auth_password` env var (plaintext) | `users.hashed_password` (Argon2id) | Phase 10 | Single-user env-var auth replaced; supports multi-user with proper credential security |
| `get_current_user` returns `str` (username) | `get_current_user` returns `User` ORM object | Phase 10 | Enables role checks, is_active check, and source-scoped queries |
| No source concept | `sources` table + `source_grants` for access control | Phase 10 | Foundation for USER-01 (search scoping) through Phase 17 (full multi-user UI) |
| passlib (maintenance mode) | pwdlib (modern successor) | 2024+ | Already installed; same API, actively maintained |

**Deprecated/outdated:**
- `AUTH_USERNAME` / `AUTH_PASSWORD` env vars: these will cease to function after Phase 10 login replacement
- `auth_settings.auth_username` / `auth_settings.auth_password`: fields should be removed from `AuthSettings` after DB login is wired

## Open Questions

1. **Bootstrap admin user mechanism**
   - What we know: After migration, users table is empty; admin endpoints require JWT from an admin
   - What's unclear: Whether to use a data migration, a CLI script, or a bootstrap endpoint
   - Recommendation: Use a CLI script `python -m app.scripts.create_admin` invoked from the Docker entrypoint if no users exist. This keeps the HTTP API clean.

2. **`files.source_id` nullable during transition**
   - What we know: Existing `files` rows have no source_id; new indexing (Phase 12) will populate it
   - What's unclear: Whether Phase 10 should backfill with a default "legacy" source or leave nulls
   - Recommendation: Leave nullable for now; `PermissionFilteredQuery` should treat `source_id IS NULL` as visible to all (or only to admin) until Phase 12 populates it. Document this as a known transition state.

3. **`source_grants` table naming**
   - What we know: REQUIREMENTS.md mentions `source_groups` table; the grant model needs to support both user and group grants
   - What's unclear: Whether to use one table with nullable user_id/group_id or two separate tables
   - Recommendation: Single `source_grants` table with nullable `user_id` and `group_id` (one populated, one null per row). Simpler query surface, matches common RBAC patterns. Add a CHECK constraint: `(user_id IS NULL) != (group_id IS NULL)`.

4. **JWT `sub` field — username vs user ID**
   - What we know: Current system stores username string in `sub`; existing test tokens use username
   - What's unclear: Whether to switch to user ID (more stable if username changes are ever supported)
   - Recommendation: Keep username in `sub` for Phase 10 to preserve backward compatibility. Username changes are not in scope for v2.0.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 9.0.2 |
| Config file | `backend/pyproject.toml` — `[tool.pytest.ini_options]` with `testpaths = ["tests"]` |
| Quick run command | `uv run --directory backend pytest tests/ -x -q` |
| Full suite command | `uv run --directory backend pytest tests/ -v` |

### Phase Requirements -> Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| FOUND-01 | `users`, `groups`, `user_groups`, `sources`, `source_grants` tables created | unit | `uv run --directory backend pytest tests/db/test_models.py -x` | ✅ extend existing |
| FOUND-01 | `files.source_id` column added | unit | `uv run --directory backend pytest tests/db/test_models.py::test_files_table_schema -x` | ✅ extend existing |
| FOUND-02 | Login with hashed DB credential succeeds | unit | `uv run --directory backend pytest tests/auth/test_router.py::test_login_success -x` | ✅ update existing |
| FOUND-02 | Login with wrong password returns 401 | unit | `uv run --directory backend pytest tests/auth/test_router.py::test_login_invalid -x` | ✅ update existing |
| FOUND-02 | Login for inactive user returns 401 | unit | `uv run --directory backend pytest tests/auth/test_router.py::test_login_inactive_user -x` | ❌ Wave 0 |
| FOUND-03 | Admin can create user via POST /api/admin/users | unit | `uv run --directory backend pytest tests/admin/test_admin_router.py::test_create_user -x` | ❌ Wave 0 |
| FOUND-03 | Non-admin cannot access admin endpoints (403) | unit | `uv run --directory backend pytest tests/admin/test_admin_router.py::test_non_admin_forbidden -x` | ❌ Wave 0 |
| FOUND-03 | Admin can deactivate user (PATCH is_active=false) | unit | `uv run --directory backend pytest tests/admin/test_admin_router.py::test_deactivate_user -x` | ❌ Wave 0 |
| FOUND-04 | Admin can create group and add user to it | unit | `uv run --directory backend pytest tests/admin/test_admin_router.py::test_create_group -x` | ❌ Wave 0 |
| FOUND-05 | Admin can register source path via API | unit | `uv run --directory backend pytest tests/admin/test_admin_router.py::test_register_source -x` | ❌ Wave 0 |
| FOUND-05 | Admin can assign source to user | unit | `uv run --directory backend pytest tests/admin/test_admin_router.py::test_assign_source_to_user -x` | ❌ Wave 0 |
| USER-01 | PermissionFilteredQuery returns only granted source IDs | unit | `uv run --directory backend pytest tests/auth/test_permissions.py -x` | ❌ Wave 0 |
| USER-01 | User with no grants gets empty source list | unit | `uv run --directory backend pytest tests/auth/test_permissions.py::test_empty_grants -x` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `uv run --directory backend pytest tests/ -x -q`
- **Per wave merge:** `uv run --directory backend pytest tests/ -v`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `tests/admin/__init__.py` — makes admin test directory a package
- [ ] `tests/admin/test_admin_router.py` — covers FOUND-03, FOUND-04, FOUND-05
- [ ] `tests/auth/test_permissions.py` — covers USER-01 (PermissionFilteredQuery)
- [ ] Update `tests/auth/test_router.py` — add `test_login_inactive_user`, update fixtures for DB-backed login

## Sources

### Primary (HIGH confidence)
- Existing codebase: `backend/app/auth/password.py` — confirms pwdlib 0.3.0 + Argon2id in use, `$argon2id$v=19$` hash prefix verified at runtime
- Existing codebase: `backend/alembic/versions/0001_initial_schema.py` + `backend/alembic/env.py` — confirms `render_as_batch=True`, migration chain structure, and `down_revision` pattern
- Existing codebase: `backend/app/db/models.py` — confirms SQLAlchemy 2.0 `Mapped`/`mapped_column` style
- Existing codebase: `backend/tests/db/conftest.py` — confirms in-memory SQLite test pattern
- `.planning/STATE.md` — `PermissionFilteredQuery base class must be built in Phase 10` architectural mandate verified
- Alembic official docs (batch mode): https://alembic.sqlalchemy.org/en/latest/batch.html — `render_as_batch=True` required for SQLite ALTER TABLE; `with op.batch_alter_table()` context manager confirmed

### Secondary (MEDIUM confidence)
- pwdlib 0.3.0 PyPI / GitHub: `PasswordHash.recommended()` confirmed to use Argon2id as of 0.3.x; verified via runtime hash prefix `$argon2id$`
- SQLAlchemy 2.0 docs: `relationship` with `secondary` table for many-to-many joins — standard pattern

### Tertiary (LOW confidence)
- Bootstrap admin pattern (CLI script vs HTTP endpoint): community convention, no authoritative source — research recommendation based on common FastAPI + Alembic project patterns

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all libraries already installed and version-verified in the project runtime
- Architecture: HIGH — migration chain, ORM model style, auth patterns, and test fixtures all confirmed from existing codebase
- Pitfalls: HIGH — SQLite batch mode, model import ordering, and auth transition breaks are confirmed from code inspection
- PermissionFilteredQuery design: MEDIUM — pattern is standard FastAPI Depends composition; specific SQL correctness requires testing

**Research date:** 2026-03-11
**Valid until:** 2026-06-11 (90 days — all stack components are in-project stable versions)
