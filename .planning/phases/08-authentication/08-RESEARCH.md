# Phase 8: Authentication - Research

**Researched:** 2026-03-10
**Domain:** FastAPI JWT authentication + SvelteKit cookie-based session management
**Confidence:** HIGH

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| AUTH-01 | JWT-based authentication with configurable user accounts | PyJWT + pwdlib on backend; credentials loaded from env vars via pydantic-settings; no DB user table needed |
| AUTH-02 | Login/logout flow with session persistence | httpOnly cookie stores JWT; SvelteKit hooks.server.ts validates cookie on every request; logout deletes cookie |
</phase_requirements>

---

## Summary

Phase 8 adds a login wall in front of the already-complete FastAPI backend and SvelteKit UI. The architecture is a thin layer: the backend issues a JWT as an httpOnly cookie on successful login, and the SvelteKit `hooks.server.ts` validates that cookie on every request, redirecting unauthenticated users to `/login`.

Because this is a personal-use application with a "small trusted team" (REQUIREMENTS.md Out of Scope: "Multi-tenant permissions"), user accounts do not need a database table. Credentials are stored in environment variables (one or more USERNAME/PASSWORD pairs) and loaded via pydantic-settings. This is the correct scope — no registration flow, no password reset, no user management UI.

The key library decisions are: **PyJWT 2.x** (FastAPI officially moved away from the abandoned python-jose in 2024), **pwdlib with Argon2** (replacement for the unmaintained passlib), and SvelteKit's built-in `cookies` API for cookie management. The existing `hooks.server.ts` already proxies `/api/*` to the backend — this phase extends it with auth validation using the `sequence()` helper so both responsibilities coexist cleanly.

**Primary recommendation:** Issue a signed JWT as an httpOnly, SameSite=Lax cookie from the FastAPI `/api/auth/login` endpoint. Validate it in SvelteKit `hooks.server.ts` using `sequence()` to layer auth on top of the existing API proxy handle. Protect all FastAPI routes with a router-level `Depends(get_current_user)`.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| PyJWT | 2.11.0 | JWT encode/decode | FastAPI officially replaced python-jose with PyJWT in 2024; actively maintained |
| pwdlib[argon2] | latest | Password hashing/verification | FastAPI's official replacement for abandoned passlib; Argon2 is memory-hard, GPU-resistant |
| pydantic-settings | already in fastapi[standard] | Load credentials from env vars | Already in stack via fastapi[standard]; standard pattern for FastAPI config |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| python-multipart | already in fastapi[standard] | Parse form data for `OAuth2PasswordRequestForm` | Required when login form sends `application/x-www-form-urlencoded` |

No new frontend libraries are needed. SvelteKit's built-in `cookies` API handles all cookie operations.

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| PyJWT | python-jose | python-jose is abandoned (last release 3 years ago, Python 3.12 deprecation warnings); PyJWT is the correct choice |
| pwdlib+Argon2 | passlib+bcrypt | passlib is unmaintained; bcrypt is less GPU-resistant than Argon2; pwdlib is the modern replacement |
| httpOnly cookie | localStorage | localStorage is XSS-vulnerable; httpOnly cookie is inaccessible to JS, preferred for security |
| env-var credentials | SQLite users table | A users table is over-engineering for a single-owner personal app; env vars match the "configurable accounts" requirement simply |
| Custom cookie OAuth2 | Auth.js / fastapi-users | Auth.js and fastapi-users add registration, email flows, OAuth providers — overkill for this use case |

**Installation:**
```bash
# Backend
uv add pyjwt "pwdlib[argon2]"
# No frontend installs needed — SvelteKit cookies API is built-in
```

---

## Architecture Patterns

### Recommended Project Structure

```
backend/app/
├── auth/
│   ├── __init__.py
│   ├── config.py          # AuthSettings (pydantic-settings): credentials, secret key, TTL
│   ├── jwt.py             # create_token(), decode_token()
│   ├── password.py        # verify_password(), get_password_hash()
│   └── dependencies.py    # get_current_user() FastAPI dependency
├── routers/
│   ├── auth.py            # POST /api/auth/login, POST /api/auth/logout
│   └── ...existing...
frontend/src/
├── routes/
│   ├── login/
│   │   ├── +page.svelte   # Login form (HTML form + use:enhance)
│   │   └── +page.server.ts # Form actions: login, logout
│   ├── +layout.server.ts  # Expose locals.user to all pages
│   └── +page.svelte       # Existing search UI (protected)
├── hooks.server.ts        # EXTENDED: sequence(authHandle, apiProxyHandle)
└── app.d.ts               # Extended: locals.user type
```

### Pattern 1: JWT Cookie Issued by FastAPI

**What:** Login endpoint validates credentials, issues JWT as httpOnly cookie on the response.
**When to use:** Every POST to `/api/auth/login`.

```python
# Source: FastAPI official docs https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/
# and https://fastapi.tiangolo.com/advanced/response-cookies/

from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Response, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from typing import Annotated
from fastapi import Depends
import jwt

router = APIRouter(prefix="/api/auth", tags=["auth"])

SECRET_KEY = settings.jwt_secret_key  # from env var
ALGORITHM = "HS256"
TOKEN_TTL_MINUTES = 60 * 8  # 8 hours

def create_access_token(subject: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_TTL_MINUTES)
    return jwt.encode({"sub": subject, "exp": expire}, SECRET_KEY, algorithm=ALGORITHM)

@router.post("/login")
async def login(
    response: Response,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
):
    if not verify_credentials(form_data.username, form_data.password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    token = create_access_token(form_data.username)
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=False,   # True in production (HTTPS)
        max_age=TOKEN_TTL_MINUTES * 60,
    )
    return {"ok": True}

@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie(key="access_token", samesite="lax", httponly=True)
    return {"ok": True}
```

### Pattern 2: FastAPI Dependency for Protected Routes

**What:** A reusable `Depends(get_current_user)` that reads the cookie and validates the JWT.
**When to use:** Applied at the APIRouter level to protect all non-auth routes.

```python
# Source: FastAPI docs https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/
from fastapi import Cookie, Depends, HTTPException, status
from jwt.exceptions import InvalidTokenError

async def get_current_user(access_token: str | None = Cookie(default=None)) -> str:
    if not access_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    try:
        payload = jwt.decode(access_token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if not username:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
        return username
    except InvalidTokenError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token invalid or expired")

# Apply to all protected routers:
protected_router = APIRouter(dependencies=[Depends(get_current_user)])
```

### Pattern 3: SvelteKit hooks.server.ts with sequence()

**What:** Extend the existing `hooks.server.ts` API proxy using `sequence()` to add auth validation before resolving.
**When to use:** Every request to any non-login route.

```typescript
// Source: SvelteKit docs https://svelte.dev/docs/kit/hooks
import { sequence } from '@sveltejs/kit/hooks';
import { redirect } from '@sveltejs/kit';
import type { Handle } from '@sveltejs/kit';

const PUBLIC_ROUTES = ['/login'];

const authHandle: Handle = async ({ event, resolve }) => {
  const token = event.cookies.get('access_token');
  const isPublic = PUBLIC_ROUTES.some(r => event.url.pathname.startsWith(r));

  if (!token && !isPublic) {
    redirect(302, '/login');
  }
  // Optionally decode token here and set event.locals.user
  event.locals.user = token ? { authenticated: true } : null;
  return resolve(event);
};

const apiProxyHandle: Handle = async ({ event, resolve }) => {
  // Existing API proxy logic (unchanged)
  if (event.url.pathname.startsWith('/api/')) {
    const target = `${BACKEND_URL}${event.url.pathname}${event.url.search}`;
    return fetch(target, {
      method: event.request.method,
      headers: event.request.headers,
      body: event.request.body,
      // @ts-expect-error - duplex required for streaming bodies in Node
      duplex: 'half'
    });
  }
  return resolve(event);
};

export const handle = sequence(authHandle, apiProxyHandle);
```

**Critical:** `authHandle` must run before `apiProxyHandle` so auth check happens before forwarding.

### Pattern 4: SvelteKit Login Page with Form Action

**What:** Native SvelteKit form action that POSTs credentials to the FastAPI backend, receives the httpOnly cookie, and redirects.
**When to use:** The `/login` route.

```typescript
// frontend/src/routes/login/+page.server.ts
// Source: SvelteKit docs https://svelte.dev/docs/kit/form-actions
import { redirect, fail } from '@sveltejs/kit';
import type { Actions } from './$types';

export const actions: Actions = {
  default: async ({ request, fetch, cookies }) => {
    const data = await request.formData();
    const username = data.get('username');
    const password = data.get('password');

    const res = await fetch('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: new URLSearchParams({ username: String(username), password: String(password) }),
    });

    if (!res.ok) {
      return fail(401, { error: 'Invalid credentials' });
    }
    // The Set-Cookie header from FastAPI is automatically forwarded to the browser
    // through SvelteKit's response pipeline.
    redirect(302, '/');
  },
};
```

### Pattern 5: Configurable Credentials via Environment Variables

**What:** User accounts stored in env vars, loaded through pydantic-settings.
**When to use:** This entire phase — no DB user table.

```python
# backend/app/auth/config.py
from pydantic_settings import BaseSettings

class AuthSettings(BaseSettings):
    jwt_secret_key: str = "change-me-in-production"
    jwt_ttl_minutes: int = 480
    # Simple single-user (or extend to comma-separated pairs for multi-user)
    auth_username: str = "admin"
    auth_password_hash: str = ""  # pwdlib hash stored in env, never plaintext

    class Config:
        env_file = ".env"

auth_settings = AuthSettings()
```

**Note:** Password hash (not plaintext) goes in `.env`. A helper script or docs section should explain how to generate the hash with `pwdlib`.

### Anti-Patterns to Avoid

- **Storing JWT in localStorage:** XSS-vulnerable. Use httpOnly cookie only.
- **Storing plaintext passwords in env vars:** Store the pwdlib/Argon2 hash, never the raw password.
- **Using python-jose:** Abandoned library; causes Python 3.12 deprecation warnings. Use PyJWT.
- **Using passlib:** Unmaintained. Use pwdlib[argon2].
- **Putting auth check in +layout.server.ts only:** Easy to bypass by navigating directly to a route. Auth must be in `hooks.server.ts`.
- **Sending cookie with `samesite="none"` without `secure=True`:** Browsers reject this combination.
- **Using `allow_origins=["*"]` with `allow_credentials=True`:** FastAPI/browsers reject this; origins must be explicit when credentials are involved.
- **Using `HTTPBearer` for cookie auth:** HTTPBearer reads the `Authorization` header, not cookies. Use `Cookie(default=None)` for cookie-based auth.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| JWT signing/verification | Custom HMAC logic | `PyJWT` | Timing attacks, algorithm confusion, expiry handling — all handled |
| Password hashing | Custom bcrypt wrapper | `pwdlib[argon2]` | Constant-time comparison, salt generation, algorithm agility built in |
| Cookie security flags | Manual header strings | `response.set_cookie()` / SvelteKit `cookies.set()` | httpOnly, SameSite, Secure flags need precise formatting |
| Route protection | Custom middleware class | FastAPI `Depends()` + SvelteKit `hooks.server.ts` | Framework patterns tested at scale; custom middleware misses edge cases |

**Key insight:** JWT libraries handle algorithm confusion attacks (`alg: none` exploit), and password libraries handle timing-safe comparison. These are non-trivial to get right from scratch.

---

## Common Pitfalls

### Pitfall 1: Cookie Not Forwarded from FastAPI Through SvelteKit Proxy
**What goes wrong:** The SvelteKit API proxy in `hooks.server.ts` forwards the request to FastAPI, FastAPI responds with `Set-Cookie`, but the cookie never reaches the browser.
**Why it happens:** The proxy `fetch()` call captures the response but SvelteKit must be told to forward the response headers (including `Set-Cookie`) back to the browser. If the proxy returns `new Response()` or manipulates headers, `Set-Cookie` may be dropped.
**How to avoid:** Return the FastAPI response object directly from the proxy handle without reconstructing it: `return fetch(target, ...)`. This passes `Set-Cookie` through untouched. Verify in browser DevTools > Network > Response Headers.
**Warning signs:** Login appears to succeed (200 from backend) but user is immediately redirected back to login on next request.

### Pitfall 2: SameSite Cookie Rejected in Development
**What goes wrong:** Cookie set with `samesite="strict"` is rejected when SvelteKit dev server (`:5173`) proxies to FastAPI (`:8000`) — browsers may treat them as cross-site.
**Why it happens:** In dev, Vite proxy makes the request appear same-origin to the browser, but cookie domain matching can still be an issue.
**How to avoid:** Use `samesite="lax"` (not `strict`) during development. Set `secure=False` in dev, `secure=True` in production.
**Warning signs:** Cookie is visible in Network tab response but absent from Application > Cookies.

### Pitfall 3: CORS Credentials Conflict
**What goes wrong:** FastAPI CORS middleware rejects requests with credentials because `allow_origins=["*"]` is used with `allow_credentials=True`.
**Why it happens:** The CORS spec prohibits wildcard origins with credentials. This is already partially configured in `main.py` with explicit origins.
**How to avoid:** Keep `allow_credentials=True` and keep `allow_origins` as explicit list (`["http://localhost:5173", "http://localhost:3000"]`). Already correct in the existing `main.py` — just ensure this is maintained when adding the auth router.
**Warning signs:** Browser console CORS error on login POST even though the endpoint exists.

### Pitfall 4: Protected API Routes Return 401 Instead of Redirect
**What goes wrong:** Unauthenticated direct API calls get a 401 JSON response (correct for API), but browser navigation to a protected UI page also gets a 401 instead of a redirect to `/login`.
**Why it happens:** FastAPI `HTTPException(401)` is correct for API consumers; the UI redirect must happen in SvelteKit `hooks.server.ts`, not in FastAPI.
**How to avoid:** The SvelteKit hook handles UI-level redirects. FastAPI returns 401 for API calls — this is correct behavior for the API contract.
**Warning signs:** Navigating to `/` shows a raw JSON `{"detail": "Not authenticated"}` in the browser.

### Pitfall 5: python-jose / passlib Deprecation Warnings
**What goes wrong:** Tests or startup emit `CryptographyDeprecationWarning` or `AttributeError` because python-jose or passlib are used.
**Why it happens:** python-jose uses deprecated cryptography APIs; passlib's `crypt` module was removed in Python 3.13.
**How to avoid:** Use PyJWT and pwdlib exclusively. Do not add python-jose or passlib to pyproject.toml.
**Warning signs:** Deprecation warnings in `pytest` output or startup logs.

### Pitfall 6: Svelte 5 Form Handling
**What goes wrong:** Login form uses `bind:value` and reactive state patterns from Svelte 4, causing type errors with the Svelte 5 rune system.
**Why it happens:** Project uses Svelte 5 runes exclusively (`$state`, `$props`).
**How to avoid:** Login page should be a plain HTML `<form method="POST">` with SvelteKit form actions — no JS reactivity needed for a login form. Use `use:enhance` for progressive enhancement only.
**Warning signs:** TypeScript errors in `+page.svelte` related to `bind:` directives.

---

## Code Examples

Verified patterns from official sources:

### pwdlib Password Hash Generation (Setup Helper)
```python
# Source: FastAPI official docs https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/
from pwdlib import PasswordHash

password_hash = PasswordHash.recommended()  # Uses Argon2 by default

def get_password_hash(password: str) -> str:
    return password_hash.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_hash.verify(plain_password, hashed_password)

# To generate a hash for .env:
# python -c "from pwdlib import PasswordHash; print(PasswordHash.recommended().hash('mypassword'))"
```

### PyJWT Token Encode/Decode
```python
# Source: PyJWT docs https://pyjwt.readthedocs.io/en/latest/usage.html
import jwt
from jwt.exceptions import InvalidTokenError

# Encode
token = jwt.encode({"sub": "admin", "exp": ...}, SECRET_KEY, algorithm="HS256")

# Decode (raises InvalidTokenError if expired or invalid)
payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
username = payload["sub"]
```

### SvelteKit Cookie Read in hooks.server.ts
```typescript
// Source: SvelteKit docs https://svelte.dev/docs/kit/hooks
const token = event.cookies.get('access_token');
// Returns undefined if not set — no need to parse headers manually
```

### SvelteKit cookies.set in Form Action
```typescript
// Source: SvelteKit docs https://svelte.dev/docs/kit/form-actions
// NOTE: For this project, cookies are SET by FastAPI and passed through.
// The SvelteKit form action just needs to forward the request and redirect.
// If implementing cookie-set on SvelteKit side (alternative approach):
cookies.set('access_token', token, {
  path: '/',
  httpOnly: true,
  sameSite: 'lax',
  secure: process.env.NODE_ENV === 'production',
  maxAge: 60 * 60 * 8,  // 8 hours
});
```

### FastAPI Cookie Dependency
```python
# Source: FastAPI docs https://fastapi.tiangolo.com/tutorial/cookie-params/
from fastapi import Cookie
from typing import Annotated

async def get_current_user(
    access_token: Annotated[str | None, Cookie()] = None
) -> str:
    if not access_token:
        raise HTTPException(status_code=401)
    ...
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| python-jose | PyJWT | 2024 (FastAPI PR #11589) | python-jose is abandoned; PyJWT is the documented standard |
| passlib + bcrypt | pwdlib + Argon2 | 2024 (FastAPI PR #13917) | passlib unmaintained; Argon2 is more GPU-resistant than bcrypt |
| `@app.on_event("startup")` | `lifespan` context manager | FastAPI 0.95+ | Already adopted in this project |
| `+layout.server.ts` route guards | `hooks.server.ts` handle | SvelteKit best practice | Layout guards can be bypassed; hooks run for every request |

**Deprecated/outdated:**
- `python-jose`: Do not use. Last release 3 years ago, Python 3.12 deprecation warnings.
- `passlib`: Do not use. Unmaintained; `crypt` module removed in Python 3.13.
- HTTPBearer class for cookie auth: HTTPBearer reads `Authorization` header, not cookies — wrong tool for this approach.

---

## Open Questions

1. **Cookie forwarding through SvelteKit proxy**
   - What we know: The existing proxy in `hooks.server.ts` returns the raw `fetch()` response, which should pass `Set-Cookie` headers through.
   - What's unclear: Whether happy-dom/vitest tests will properly simulate cookie round-trips, or if cookie-based auth tests need to be integration tests only.
   - Recommendation: Backend auth logic (token creation, verification, credential check) should be unit-tested with pytest. Frontend auth flow (redirect behavior) should be tested with vitest component tests for the login form only — not full cookie round-trip tests. Mark cookie forwarding as a human-verify checkpoint.

2. **Multi-user support format in env vars**
   - What we know: AUTH-01 says "configurable accounts" (plural possible). REQUIREMENTS.md says "small trusted team, basic auth is enough."
   - What's unclear: Whether the planner should design for one user or a simple multi-user format (e.g., `AUTH_USERS=user1:hash1,user2:hash2`).
   - Recommendation: Design for single user initially (`AUTH_USERNAME` + `AUTH_PASSWORD_HASH`). Adding multi-user support later is additive, not a rewrite. Keep it simple for MVP.

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 9.0+ (backend), vitest 4.x (frontend) |
| Config file | `backend/pyproject.toml` [tool.pytest.ini_options], `frontend/vite.config.ts` |
| Quick run command | `cd backend && uv run pytest tests/auth/ -x` (backend) / `cd frontend && npx vitest run src/tests/auth/` |
| Full suite command | `cd backend && uv run pytest` / `cd frontend && npx vitest run` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| AUTH-01 | `create_access_token()` produces a decodable JWT with correct `sub` and `exp` | unit | `uv run pytest tests/auth/test_jwt.py -x` | Wave 0 |
| AUTH-01 | `verify_password()` returns True for correct password, False for wrong | unit | `uv run pytest tests/auth/test_password.py -x` | Wave 0 |
| AUTH-01 | `POST /api/auth/login` with valid credentials returns 200 and sets `access_token` cookie | unit (TestClient) | `uv run pytest tests/auth/test_router.py::test_login_success -x` | Wave 0 |
| AUTH-01 | `POST /api/auth/login` with invalid credentials returns 401 | unit (TestClient) | `uv run pytest tests/auth/test_router.py::test_login_invalid -x` | Wave 0 |
| AUTH-01 | `GET /api/health` without cookie returns 401 | unit (TestClient) | `uv run pytest tests/auth/test_router.py::test_protected_without_token -x` | Wave 0 |
| AUTH-01 | `GET /api/health` with valid cookie returns 200 | unit (TestClient) | `uv run pytest tests/auth/test_router.py::test_protected_with_token -x` | Wave 0 |
| AUTH-02 | Login page renders username + password fields and submit button | unit (vitest) | `npx vitest run src/tests/auth/LoginPage.test.ts` | Wave 0 |
| AUTH-02 | `POST /api/auth/logout` deletes the access_token cookie | unit (TestClient) | `uv run pytest tests/auth/test_router.py::test_logout_clears_cookie -x` | Wave 0 |
| AUTH-02 | Unauthenticated navigation redirected to /login (SvelteKit hook) | manual-only | N/A — requires real browser + cookie | Human-verify checkpoint |
| AUTH-02 | Session persists after browser refresh (cookie survives) | manual-only | N/A — requires real browser | Human-verify checkpoint |

### Sampling Rate

- **Per task commit:** `uv run pytest tests/auth/ -x` (backend) or `npx vitest run src/tests/auth/` (frontend)
- **Per wave merge:** `uv run pytest && npx vitest run`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `backend/tests/auth/__init__.py` — auth test package
- [ ] `backend/tests/auth/test_jwt.py` — covers AUTH-01 JWT creation/verification
- [ ] `backend/tests/auth/test_password.py` — covers AUTH-01 password hashing
- [ ] `backend/tests/auth/test_router.py` — covers AUTH-01 endpoint behavior and AUTH-02 logout
- [ ] `frontend/src/tests/auth/LoginPage.test.ts` — covers AUTH-02 login form rendering
- [ ] `backend/app/auth/__init__.py` — auth module package

---

## Sources

### Primary (HIGH confidence)
- FastAPI official docs (https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/) — JWT auth patterns, PyJWT, pwdlib
- FastAPI PR #11589 (https://github.com/fastapi/fastapi/pull/11589) — documented switch from python-jose to PyJWT
- FastAPI PR #13917 (https://github.com/fastapi/fastapi/pull/13917) — documented switch from passlib to pwdlib+Argon2
- SvelteKit official docs (https://svelte.dev/docs/kit/hooks) — hooks.server.ts handle + sequence()
- SvelteKit official docs (https://svelte.dev/docs/kit/form-actions) — form actions and cookies.set()
- PyJWT docs (https://pyjwt.readthedocs.io/en/latest/) v2.11.0 — encode/decode patterns

### Secondary (MEDIUM confidence)
- retz.dev FastAPI JWT + cookie blog (https://retz.dev/blog/jwt-and-cookie-auth-in-fastapi) — httpOnly cookie pattern verified against FastAPI docs
- joyofcode.xyz SvelteKit auth (https://joyofcode.xyz/sveltekit-authentication-using-cookies) — hooks.server.ts + form action pattern verified against SvelteKit docs
- FastAPI discussion #9587, #11345 (GitHub) — python-jose abandonment confirmed by community + maintainers

### Tertiary (LOW confidence)
- None — all key claims verified against official sources

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — FastAPI official docs explicitly recommend PyJWT + pwdlib as of 2024
- Architecture: HIGH — patterns verified against SvelteKit docs and FastAPI docs
- Pitfalls: MEDIUM — cookie forwarding behavior through SvelteKit proxy needs live verification (human-verify checkpoint recommended)

**Research date:** 2026-03-10
**Valid until:** 2026-09-10 (stable ecosystem; PyJWT and SvelteKit cookies API are not fast-moving)
