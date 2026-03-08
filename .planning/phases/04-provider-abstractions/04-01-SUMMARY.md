---
phase: 04-provider-abstractions
plan: "01"
subsystem: backend-providers
tags: [tdd, protocols, abstractions, embedding, llm, vector-db, red-phase]
dependency_graph:
  requires: []
  provides:
    - app.providers.base (EmbeddingProvider, LLMProvider, VectorDBProvider protocols)
    - backend/tests/providers/ (8 failing tests covering INFRA-04a through INFRA-04d)
  affects:
    - plan-04-02 (implements factory.py and concrete providers to make tests pass)
tech_stack:
  added:
    - sentence-transformers==5.2.3
    - qdrant-client==1.17.0
    - ollama==0.6.1
    - torch==2.10.0 (transitive via sentence-transformers)
  patterns:
    - typing.Protocol with @runtime_checkable for structural subtyping
    - TDD RED phase: tests written before implementation
key_files:
  created:
    - backend/app/providers/__init__.py
    - backend/app/providers/base.py
    - backend/app/providers/embedding/__init__.py
    - backend/app/providers/llm/__init__.py
    - backend/app/providers/vector_db/__init__.py
    - backend/tests/providers/__init__.py
    - backend/tests/providers/test_embedding_provider.py
    - backend/tests/providers/test_llm_provider.py
    - backend/tests/providers/test_vector_db_provider.py
  modified:
    - backend/pyproject.toml (added 3 library dependencies)
    - uv.lock (updated with 29 new packages)
decisions:
  - "@runtime_checkable Protocols used for all three interfaces — structural typing enables no-subclassing concrete implementations"
  - "Factory function imports deferred (lazy) inside if-branches to prevent top-level import errors when a provider's library is unavailable"
  - "MockEmbeddingProvider returns 768-dim zero-vectors (matches nomic-embed-text-v1.5 dimensionality)"
  - "QdrantMemoryVectorDBProvider uses QdrantClient(':memory:') — real Qdrant logic in-process, no custom fake needed"
metrics:
  duration: "4min"
  completed: "2026-03-08"
  tasks_completed: 2
  files_created: 9
  files_modified: 2
---

# Phase 4 Plan 1: Provider Protocol Interfaces and RED Phase Tests Summary

Three @runtime_checkable Protocol interfaces (EmbeddingProvider, LLMProvider, VectorDBProvider) defined in base.py with sentence-transformers, qdrant-client, and ollama installed; 8 failing tests written covering protocol satisfaction, method contracts, and swap-by-env-var — RED phase complete.

## What Was Built

### Protocol Interfaces (base.py)

Three `typing.Protocol` classes define the contracts for all provider backends:

- `EmbeddingProvider`: `embed(texts) -> list[list[float]]` + `model_name` property
- `LLMProvider`: `generate(prompt) -> str`
- `VectorDBProvider`: `upsert()`, `search()`, `ensure_collection()`

All are `@runtime_checkable` to support `isinstance()` checks in tests and factory validation.

### Package Skeleton

```
backend/app/providers/
├── __init__.py
├── base.py          # Protocol definitions
├── embedding/
│   └── __init__.py
├── llm/
│   └── __init__.py
└── vector_db/
    └── __init__.py
```

### Failing Tests (RED Phase)

8 tests across 3 files, all failing with `ModuleNotFoundError: No module named 'app.providers.factory'`:

| File | Tests | Covers |
|------|-------|--------|
| test_embedding_provider.py | 3 | INFRA-04a, INFRA-04d |
| test_llm_provider.py | 2 | INFRA-04b |
| test_vector_db_provider.py | 3 | INFRA-04c |

## Commits

| Hash | Message |
|------|---------|
| 411e8ee | feat(04-01): install provider libraries and define Protocol interfaces |
| d5b9ea2 | test(04-01): add failing tests for all three providers (RED phase) |

## Verification Results

1. `from app.providers.base import EmbeddingProvider, LLMProvider, VectorDBProvider` — exits 0
2. `pytest tests/providers/ --collect-only -q` — 3 collection errors (expected: factory.py missing)
3. Tests FAIL — RED phase confirmed
4. `import sentence_transformers, qdrant_client, ollama` — exits 0

## Deviations from Plan

None — plan executed exactly as written.

## Self-Check: PASSED

- backend/app/providers/base.py — FOUND
- backend/app/providers/__init__.py — FOUND
- backend/app/providers/embedding/__init__.py — FOUND
- backend/app/providers/llm/__init__.py — FOUND
- backend/app/providers/vector_db/__init__.py — FOUND
- backend/tests/providers/__init__.py — FOUND
- backend/tests/providers/test_embedding_provider.py — FOUND
- backend/tests/providers/test_llm_provider.py — FOUND
- backend/tests/providers/test_vector_db_provider.py — FOUND
- Commit 411e8ee — FOUND
- Commit d5b9ea2 — FOUND
