---
phase: 4
slug: provider-abstractions
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-08
---

# Phase 4 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 9.x |
| **Config file** | `backend/pyproject.toml` `[tool.pytest.ini_options]` testpaths = ["tests"] |
| **Quick run command** | `uv run --directory backend pytest tests/providers/ -x -q` |
| **Full suite command** | `uv run --directory backend pytest -x -q` |
| **Estimated runtime** | ~10 seconds |

---

## Sampling Rate

- **After every task commit:** Run `uv run --directory backend pytest tests/providers/ -x -q`
- **After every plan wave:** Run `uv run --directory backend pytest -x -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 10 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 4-01-01 | 01 | 0 | INFRA-04a | unit | `uv run --directory backend pytest tests/providers/test_embedding_provider.py -x` | ❌ W0 | ⬜ pending |
| 4-01-02 | 01 | 0 | INFRA-04b | unit | `uv run --directory backend pytest tests/providers/test_llm_provider.py -x` | ❌ W0 | ⬜ pending |
| 4-01-03 | 01 | 0 | INFRA-04c | unit | `uv run --directory backend pytest tests/providers/test_vector_db_provider.py -x` | ❌ W0 | ⬜ pending |
| 4-01-04 | 01 | 0 | INFRA-04d | unit | `uv run --directory backend pytest tests/providers/ -k "swap" -x` | ❌ W0 | ⬜ pending |
| 4-02-01 | 02 | 1 | INFRA-04a | unit | `uv run --directory backend pytest tests/providers/test_embedding_provider.py -x` | ✅ | ⬜ pending |
| 4-02-02 | 02 | 1 | INFRA-04b | unit | `uv run --directory backend pytest tests/providers/test_llm_provider.py -x` | ✅ | ⬜ pending |
| 4-02-03 | 02 | 1 | INFRA-04c | unit | `uv run --directory backend pytest tests/providers/test_vector_db_provider.py -x` | ✅ | ⬜ pending |
| 4-02-04 | 02 | 1 | INFRA-04d | unit | `uv run --directory backend pytest tests/providers/ -k "swap" -x` | ✅ | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `backend/tests/providers/__init__.py` — package init
- [ ] `backend/tests/providers/test_embedding_provider.py` — covers INFRA-04a, INFRA-04d
- [ ] `backend/tests/providers/test_llm_provider.py` — covers INFRA-04b
- [ ] `backend/tests/providers/test_vector_db_provider.py` — covers INFRA-04c
- [ ] `backend/app/providers/__init__.py` — package init

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| nomic-embed-text-v1.5 model downloads and encodes text | INFRA-04a | Requires model download (~270MB); not suitable for CI | Run `uv run --directory backend python -c "from app.providers.embedding import SentenceTransformerEmbeddingProvider; p = SentenceTransformerEmbeddingProvider(); print(len(p.embed('hello')))"` |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 10s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
