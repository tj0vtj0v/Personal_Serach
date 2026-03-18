---
phase: 18
slug: integration-hardening
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-18
---

# Phase 18 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.x (backend) + Vitest 4.x (frontend) |
| **Config file** | `backend/pyproject.toml` → `[tool.pytest.ini_options]` / `frontend/vite.config.ts` |
| **Quick run command** | `uv run --package personalsearch-backend pytest backend/tests/ -x -q && cd frontend && npx vitest run` |
| **Full suite command** | `uv run --package personalsearch-backend pytest backend/tests/ -v && cd frontend && npx vitest run --reporter=verbose` |
| **Estimated runtime** | ~60 seconds |

---

## Sampling Rate

- **After every task commit:** Run `uv run --package personalsearch-backend pytest backend/tests/ -x -q && cd frontend && npx vitest run`
- **After every plan wave:** Run full suite (same commands with `-v` verbose)
- **Before `/gsd:verify-work`:** Full suite must be green + manual smoke on Windows RTX 4070 Ti
- **Max feedback latency:** 60 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 18-01-01 | 01 | 1 | cross-cutting | file-system | `test -f frontend/src/lib/stub-data.ts && exit 1 \|\| exit 0` | ✅ | ⬜ pending |
| 18-01-02 | 01 | 1 | cross-cutting | unit | `cd frontend && npx vitest run` | ✅ | ⬜ pending |
| 18-01-03 | 01 | 1 | cross-cutting | grep | `grep RECOGNITION_BATCH_SIZE compose.4070ti.yml compose.jetson.yml` | ✅ | ⬜ pending |
| 18-01-04 | 01 | 1 | cross-cutting | unit | `uv run --package personalsearch-backend pytest backend/tests/ -x -q` | ✅ | ⬜ pending |
| 18-02-01 | 02 | 2 | cross-cutting | manual | Manual smoke run on Windows RTX 4070 Ti | N/A | ⬜ pending |
| 18-02-02 | 02 | 2 | cross-cutting | file-system | `bash scripts/e2e-smoke.sh` | ❌ W0 | ⬜ pending |
| 18-03-01 | 03 | 3 | cross-cutting | build | `docker buildx build --platform linux/arm64 -f backend/Dockerfile .` | ✅ | ⬜ pending |
| 18-03-02 | 03 | 3 | cross-cutting | manual | Jetson Xavier deployment smoke run | N/A | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `scripts/e2e-smoke.sh` — end-to-end smoke test script covering all 46 requirements

*Note: This phase inherits the existing fully-green test infrastructure from Phases 10–17. The only Wave 0 artifact needed is the new e2e smoke script.*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Windows RTX 4070 Ti full index + search | All 46 v2.0 requirements | Requires physical hardware with RTX 4070 Ti and real documents | Boot `docker compose -f compose.yml -f compose.4070ti.yml up`, run full index on test collection (PDF, DOCX, images, video), verify text/image/face search results are non-stub |
| Jetson Xavier ARM64 deployment | All 46 v2.0 requirements | Requires physical Jetson Xavier hardware | Boot `docker compose -f compose.yml -f compose.jetson.yml up` on Jetson, complete full index run, verify search results without OOM-kill |
| SRCS-02 SSH source smoke | REQ-SRCS-02 | Requires live SSH target | Configure SSH source via admin UI, trigger index, verify files appear in results |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 60s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
