# Project Retrospective

*A living document updated after each milestone. Lessons feed forward into future planning.*

## Milestone: v1.0 — MVP

**Shipped:** 2026-03-10
**Phases:** 9 | **Plans:** 20 | **Timeline:** 4 days (2026-03-06 → 2026-03-10)

### What Was Built

- uv workspace monorepo with FastAPI + SvelteKit 5, single-command dev launch via concurrently
- Docker Compose with GPU passthrough overlay files for RTX 4070 Ti, Jetson Xavier, and VPS
- SQLite metadata DB (SQLAlchemy 2.0 + Alembic) with embedding model version mismatch detection
- @runtime_checkable Protocol interfaces for embedding/LLM/vector DB with hardware auto-detection
- File crawler: recursive discovery, 14-pattern exclusions, SHA-256 incremental change detection, cascade delete, IndexRun history
- Full SvelteKit search UI: streaming dual-AI-summary animation, filters, inline image thumbnails, JWT httpOnly cookie auth
- scripts/deploy.sh single-command launcher with per-target compose overlay selection

### What Worked

- **Infrastructure-first sequencing**: Deferring search until v2 meant each phase had a single clear concern — no scope ambiguity mid-phase
- **TDD RED/GREEN split**: Separating failing stubs (plan N-01) from implementation (plan N-02/03) clarified contracts before writing code and caught API mismatches early
- **Deferred imports in RED stubs**: Placing `from app.x import Y` inside test function bodies (not module top) let pytest collect without crashing on missing modules — clean RED without collection-time errors
- **@runtime_checkable Protocols**: Zero subclassing required in test mocks — structural typing let mock providers satisfy interfaces without inheritance boilerplate
- **Per-target compose overlays**: Base `compose.yml` works CPU-only by default; GPU and VPS configs layered via COMPOSE_FILE env var — smooth target switching

### What Was Inefficient

- **Phase 6 ROADMAP not updated**: The progress table still showed "2/3 In Progress" even after Phase 6 was verified complete (a docs commit updated the summary but not the table) — caught only at milestone archival
- **STATE.md velocity tracking partial**: Metrics were not consistently updated per plan; `percent: 94%` remained stale at archival even though all 20 plans were done
- **Human-verify checkpoint backlog**: Two phases (07-03, 09-02) left `checkpoint:human-verify Task 3 pending` in STATE — the verification steps were done but the STATE stopped_at field wasn't cleared before archiving

### Patterns Established

- `uv workspace root`: root `pyproject.toml` has only `[tool.uv.workspace]` — no `[project]` section to avoid uv sync errors
- `uv run --directory backend`: always run backend commands via `uv run --directory backend` to ensure correct venv
- TDD plan split: odd-numbered plans (01, 03) = RED stubs; even-numbered plans = GREEN implementations
- Deferred imports: `from app.X import Y` inside test function body for RED phase — keeps pytest collection clean
- Compose overlay pattern: `COMPOSE_FILE=compose.yml:compose.4070ti.yml` in `.env` for GPU targets
- `dependency_overrides` for bypassing auth in tests (then removed for public health endpoint)
- `dirs[:] = [...]` in-place pruning in `Path.walk()` for directory exclusion — reassignment has no effect on traversal

### Key Lessons

1. **Keep progress table in sync with phase completions**: The ROADMAP progress table needs updating at the same time as the phase header checkbox — a one-line edit that prevents confusion at archival.
2. **STATE.md `stopped_at` should be cleared when a phase completes**: Leaving checkpoint notes in stopped_at causes misleading state when the next person reads it.
3. **Auth simplification is valid for personal tools**: Switching from Argon2id to plaintext `AUTH_PASSWORD` was the right call — document it explicitly (in PROJECT.md Key Decisions) so future contributors understand the intentional tradeoff.
4. **Stub UI first, wire later**: Building the SvelteKit UI entirely against stub data in v1 produced a faster, cleaner component library that v2 can wire to real APIs without touching component internals.

### Cost Observations

- Model mix: ~100% sonnet (quality profile)
- Sessions: multiple across 4 days
- Notable: 9 phases × 20 plans completed in 4 days with atomic commits per task — consistent execution velocity throughout

---

## Cross-Milestone Trends

### Process Evolution

| Milestone | Phases | Plans | Key Change |
|-----------|--------|-------|------------|
| v1.0 MVP | 9 | 20 | Infrastructure-first sequencing; TDD RED/GREEN plan split established |

### Cumulative Quality

| Milestone | Backend Tests | Frontend Tests | LOC |
|-----------|---------------|----------------|-----|
| v1.0 MVP | 46+ passing | 17 passing | ~3,143 |

### Top Lessons (Verified Across Milestones)

1. TDD RED/GREEN plan split catches API contract mismatches before implementation begins
2. Deferred imports in RED stubs keep pytest collection clean across all phases
