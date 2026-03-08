---
phase: 04-provider-abstractions
plan: "02"
subsystem: backend-providers
tags: [providers, factory, embedding, llm, vector-db, green-phase, tdd]
dependency_graph:
  requires:
    - plan-04-01 (Protocol interfaces and RED-phase tests)
  provides:
    - app.providers.factory (get_embedding_provider, get_llm_provider, get_vector_db_provider)
    - app.providers.embedding.mock (MockEmbeddingProvider)
    - app.providers.embedding.sentence_transformers (SentenceTransformersEmbeddingProvider)
    - app.providers.llm.mock (MockLLMProvider)
    - app.providers.llm.ollama (OllamaLLMProvider)
    - app.providers.vector_db.qdrant (QdrantVectorDBProvider)
    - app.providers.vector_db.qdrant_memory (QdrantMemoryVectorDBProvider)
  affects:
    - Any consumer that calls get_embedding_provider(), get_llm_provider(), get_vector_db_provider()
tech_stack:
  added: []
  patterns:
    - Lazy imports inside if-branches in factory.py to prevent top-level ImportError
    - QdrantMemoryVectorDBProvider inherits QdrantVectorDBProvider, skips super().__init__() to avoid network
    - MockLLMProvider embeds prompt substring in response to satisfy containment assertion
key_files:
  created:
    - backend/app/providers/factory.py
    - backend/app/providers/embedding/mock.py
    - backend/app/providers/embedding/sentence_transformers.py
    - backend/app/providers/llm/mock.py
    - backend/app/providers/llm/ollama.py
    - backend/app/providers/vector_db/qdrant.py
    - backend/app/providers/vector_db/qdrant_memory.py
  modified: []
decisions:
  - "Lazy imports inside factory if-branches prevent ImportError when concrete library unavailable for a given provider"
  - "QdrantMemoryVectorDBProvider skips super().__init__() and directly sets self._client = QdrantClient(':memory:') to avoid network connection"
  - "query_points() used instead of deprecated search() in QdrantVectorDBProvider (qdrant-client 1.17.x)"
  - "trust_remote_code=True required for SentenceTransformer with nomic-ai/nomic-embed-text-v1.5"
metrics:
  duration: "1min"
  completed: "2026-03-08"
  tasks_completed: 2
  files_created: 7
  files_modified: 0
---

# Phase 4 Plan 2: Concrete Provider Implementations and Factory Module Summary

Seven concrete provider files and a lazy-import factory module turn all 8 RED-phase provider tests GREEN — any provider swapped by setting one env var, zero network I/O during test execution.

## What Was Built

### Concrete Provider Implementations

Six implementation files satisfying their respective Protocol interfaces:

| File | Class | Notes |
|------|-------|-------|
| embedding/mock.py | MockEmbeddingProvider | 768-dim zero-vectors, no model download |
| embedding/sentence_transformers.py | SentenceTransformersEmbeddingProvider | trust_remote_code=True required for nomic |
| llm/mock.py | MockLLMProvider | Returns string containing prompt substring |
| llm/ollama.py | OllamaLLMProvider | Uses ollama.Client(host=...) for configurable host |
| vector_db/qdrant.py | QdrantVectorDBProvider | query_points() not deprecated search() |
| vector_db/qdrant_memory.py | QdrantMemoryVectorDBProvider | QdrantClient(':memory:'), skips super().__init__() |

### Factory Module (factory.py)

Three factory functions with lazy imports — concrete libraries loaded only when their branch executes:

```
EMBEDDING_PROVIDER=mock              → MockEmbeddingProvider
EMBEDDING_PROVIDER=sentence_transformers → SentenceTransformersEmbeddingProvider (default)

LLM_PROVIDER=mock                   → MockLLMProvider
LLM_PROVIDER=ollama                  → OllamaLLMProvider (default)

VECTOR_DB_PROVIDER=memory            → QdrantMemoryVectorDBProvider
VECTOR_DB_PROVIDER=qdrant            → QdrantVectorDBProvider (default)
```

## Verification Results

1. `pytest tests/providers/ -x -q` — 8 passed (GREEN phase complete)
2. `pytest -x -q` — 17 passed, 0 failures (no regression in existing Phase 03 DB tests)
3. Factory returns MockEmbeddingProvider with `model_name == "mock-embedding-model"` — confirmed
4. QdrantMemoryVectorDBProvider ensure_collection + upsert + search round-trip — confirmed

## Commits

| Hash | Message |
|------|---------|
| 5700f5f | feat(04-02): implement concrete embedding, LLM, and vector DB providers |
| 66bda89 | feat(04-02): implement factory module with lazy provider imports — GREEN phase |

## Deviations from Plan

None — plan executed exactly as written.

## Self-Check: PASSED

- backend/app/providers/factory.py — FOUND
- backend/app/providers/embedding/mock.py — FOUND
- backend/app/providers/embedding/sentence_transformers.py — FOUND
- backend/app/providers/llm/mock.py — FOUND
- backend/app/providers/llm/ollama.py — FOUND
- backend/app/providers/vector_db/qdrant.py — FOUND
- backend/app/providers/vector_db/qdrant_memory.py — FOUND
- Commit 5700f5f — FOUND
- Commit 66bda89 — FOUND
