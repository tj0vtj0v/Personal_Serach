# Milestones

## v1.0 MVP (Shipped: 2026-03-10)

**Phases completed:** 9 phases (1–9), 20 plans
**Timeline:** 2026-03-06 → 2026-03-10 (4 days)
**Git commits:** 114
**Lines of code:** ~1,929 Python, ~1,214 Svelte/TypeScript (~3,143 total)

**Delivered:** Infrastructure-first MVP — a fully scaffolded, containerized, and deployable foundation with file crawling, a functional web UI shell, JWT authentication, and per-target Docker Compose configs. No text extraction, OCR, or real search yet — those ship in v2.

**Key accomplishments:**
1. uv workspace monorepo with FastAPI backend and SvelteKit 5 frontend, single-command dev launch via concurrently
2. Docker Compose with GPU passthrough for RTX 4070 Ti, Jetson Xavier, and VPS with per-target overlay files
3. SQLite metadata DB (SQLAlchemy 2.0 + Alembic) tracking files, chunks, and indexing runs with embedding model version mismatch detection
4. Swappable @runtime_checkable Protocol interfaces for embedding, LLM, and vector DB backends with hardware auto-detection for appropriate model sizing
5. File crawler with recursive discovery, 14-pattern smart exclusions, SHA-256 incremental change detection, cascade delete, and IndexRun history
6. Full SvelteKit search UI (streaming dual-AI-summary, filters, inline thumbnails) + JWT httpOnly cookie auth + per-target scripts/deploy.sh launcher

**Archive:** `.planning/milestones/v1.0-ROADMAP.md`, `.planning/milestones/v1.0-REQUIREMENTS.md`

---
