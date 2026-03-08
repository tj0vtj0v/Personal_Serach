# Phase 4: Provider Abstractions - Research

**Researched:** 2026-03-08
**Domain:** Python abstract interfaces (Protocol/ABC), sentence-transformers, qdrant-client, ollama, dependency injection
**Confidence:** HIGH

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| INFRA-04 | Provider abstraction interfaces (embedding, LLM, vector DB) for swappable backends | Protocol-based interfaces + concrete implementations + mock/in-memory alternatives enable configuration-driven swapping without changing calling code |
</phase_requirements>

---

## Summary

Phase 4 introduces three provider interfaces — `EmbeddingProvider`, `LLMProvider`, and `VectorDBProvider` — that allow the application to swap backends by changing configuration rather than code. Python's `typing.Protocol` is the standard modern mechanism for this: it provides structural subtyping (duck typing) with static type checking support, no mandatory inheritance, and straightforward test mocking via concrete stub classes. The ABC approach is an acceptable alternative but couples implementations to the base class hierarchy unnecessarily.

Each interface has one real implementation (sentence-transformers for embeddings, Ollama Python client for LLM, qdrant-client for vector DB) and one mock/stub implementation used during testing. The Qdrant client's built-in `":memory:"` mode means the VectorDB mock can actually run real Qdrant logic in-process — no fake needed. FastAPI's `Depends()` mechanism wires the active provider into routes, making swap-by-config straightforward via an env-var-driven factory function.

The project already uses `pydantic-settings` (via FastAPI standard extras), `pytest`, `monkeypatch`, and `unittest.mock` — all of which integrate cleanly with this pattern. No new testing infrastructure is required.

**Primary recommendation:** Use `typing.Protocol` for all three interfaces, env-var-driven factory functions to select implementations, `QdrantClient(":memory:")` for the VectorDB test stub, and in-process `SentenceTransformer` for embedding tests (no mocking needed — sentence-transformers runs fully offline with cached models).

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| sentence-transformers | 5.2.3 | Local embedding generation | De-facto standard for local text embeddings; works fully offline; supports nomic-embed-text models |
| qdrant-client | 1.17.0 | Vector DB operations + in-memory mode | Already deployed via Docker; built-in `:memory:` mode eliminates need for fake in tests |
| ollama | 0.6.1 | LLM text generation via local Ollama | Official Python client; already deployed in Docker stack |
| typing (stdlib) | 3.12 stdlib | Protocol interface definitions | No extra install; `Protocol` is the modern Python interface mechanism |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| pydantic-settings | 2.x (via fastapi[standard]) | Env-var config reading for provider selection | Already present; drives which provider class to instantiate |
| pytest + unittest.mock | Already installed | Testing mock providers | Use concrete stub classes (not MagicMock) for better type checking |
| torch | via sentence-transformers | Tensor backend for embeddings | Installed transitively; no direct version pinning needed |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `typing.Protocol` | `abc.ABC` + `abstractmethod` | ABC enforces nominal subtyping (explicit subclassing required); Protocol allows retroactive implementation — prefer Protocol |
| `QdrantClient(":memory:")` | Custom fake `VectorDBProvider` | The real client in memory mode is more faithful; use it |
| Concrete stub class for LLM mock | `unittest.mock.MagicMock` | Stub class gives type-checked, predictable responses; MagicMock can mask signature errors |

**Installation:**
```bash
# From backend/ directory
uv add sentence-transformers qdrant-client ollama
```

Note: `torch` is installed transitively by sentence-transformers. On the VPS (CPU-only), sentence-transformers pulls CPU-only torch automatically. No CUDA-specific pinning needed at this phase — that's a Phase 5 concern.

---

## Architecture Patterns

### Recommended Project Structure

```
backend/app/providers/
├── __init__.py
├── base.py              # Protocol definitions: EmbeddingProvider, LLMProvider, VectorDBProvider
├── factory.py           # Provider factory: reads env vars, returns concrete instance
├── embedding/
│   ├── __init__.py
│   ├── sentence_transformers.py   # SentenceTransformersEmbeddingProvider
│   └── mock.py                    # MockEmbeddingProvider (returns deterministic zero-vectors)
├── llm/
│   ├── __init__.py
│   ├── ollama.py          # OllamaLLMProvider
│   └── mock.py            # MockLLMProvider (returns canned response)
└── vector_db/
    ├── __init__.py
    ├── qdrant.py           # QdrantVectorDBProvider (connects to running Qdrant)
    └── qdrant_memory.py    # QdrantMemoryVectorDBProvider (QdrantClient(":memory:"))
```

```
backend/tests/providers/
├── __init__.py
├── test_embedding_provider.py
├── test_llm_provider.py
└── test_vector_db_provider.py
```

### Pattern 1: Protocol-Based Interface Definition

**What:** Define each provider as a `typing.Protocol`. Concrete implementations satisfy the protocol implicitly (no subclassing required).
**When to use:** All three provider interfaces.

```python
# Source: https://peps.python.org/pep-0544/ + https://typing.python.org/en/latest/spec/protocol.html
from typing import Protocol, runtime_checkable

@runtime_checkable
class EmbeddingProvider(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts. Returns one float vector per input."""
        ...

    @property
    def model_name(self) -> str:
        """Identifier string matching CURRENT_EMBEDDING_MODEL."""
        ...

@runtime_checkable
class LLMProvider(Protocol):
    def generate(self, prompt: str) -> str:
        """Generate a text completion for the given prompt."""
        ...

@runtime_checkable
class VectorDBProvider(Protocol):
    def upsert(self, collection: str, ids: list[str], vectors: list[list[float]], payloads: list[dict]) -> None:
        """Insert or update vectors with associated payloads."""
        ...

    def search(self, collection: str, query_vector: list[float], limit: int) -> list[dict]:
        """Return top-limit nearest neighbours with their payloads."""
        ...

    def ensure_collection(self, collection: str, vector_size: int) -> None:
        """Create collection if it does not already exist."""
        ...
```

Note: `@runtime_checkable` is used here to enable `isinstance()` checks in factory validation, but the primary value is static type-checking via mypy/pyright — not runtime isinstance usage.

### Pattern 2: Env-Var-Driven Factory

**What:** A factory module reads an env var (e.g., `EMBEDDING_PROVIDER=sentence_transformers`) and returns the appropriate concrete instance.
**When to use:** Application startup and test fixtures that need to override provider.

```python
# backend/app/providers/factory.py
import os
from app.providers.base import EmbeddingProvider, LLMProvider, VectorDBProvider


def get_embedding_provider() -> EmbeddingProvider:
    provider = os.getenv("EMBEDDING_PROVIDER", "sentence_transformers")
    if provider == "sentence_transformers":
        from app.providers.embedding.sentence_transformers import SentenceTransformersEmbeddingProvider
        return SentenceTransformersEmbeddingProvider()
    if provider == "mock":
        from app.providers.embedding.mock import MockEmbeddingProvider
        return MockEmbeddingProvider()
    raise ValueError(f"Unknown EMBEDDING_PROVIDER: {provider!r}")


def get_llm_provider() -> LLMProvider:
    provider = os.getenv("LLM_PROVIDER", "ollama")
    if provider == "ollama":
        from app.providers.llm.ollama import OllamaLLMProvider
        return OllamaLLMProvider(
            host=os.getenv("OLLAMA_HOST", "http://localhost:11434"),
            model=os.getenv("OLLAMA_MODEL", "llama3.2"),
        )
    if provider == "mock":
        from app.providers.llm.mock import MockLLMProvider
        return MockLLMProvider()
    raise ValueError(f"Unknown LLM_PROVIDER: {provider!r}")


def get_vector_db_provider() -> VectorDBProvider:
    provider = os.getenv("VECTOR_DB_PROVIDER", "qdrant")
    if provider == "qdrant":
        from app.providers.vector_db.qdrant import QdrantVectorDBProvider
        return QdrantVectorDBProvider(
            host=os.getenv("QDRANT_HOST", "localhost"),
            port=int(os.getenv("QDRANT_PORT", "6333")),
        )
    if provider == "memory":
        from app.providers.vector_db.qdrant_memory import QdrantMemoryVectorDBProvider
        return QdrantMemoryVectorDBProvider()
    raise ValueError(f"Unknown VECTOR_DB_PROVIDER: {provider!r}")
```

### Pattern 3: FastAPI Dependency Wiring

**What:** Use `fastapi.Depends` with the factory functions so routes receive the configured provider.
**When to use:** Any FastAPI route or lifespan hook that needs a provider.

```python
# In a route file
from fastapi import Depends
from app.providers.factory import get_embedding_provider
from app.providers.base import EmbeddingProvider

@router.post("/embed")
def embed_text(texts: list[str], provider: EmbeddingProvider = Depends(get_embedding_provider)):
    return provider.embed(texts)
```

For testing, override with `app.dependency_overrides`:
```python
app.dependency_overrides[get_embedding_provider] = lambda: MockEmbeddingProvider()
```

### Pattern 4: Concrete Implementations

**Sentence-transformers embedding:**
```python
# Source: https://sbert.net/
from sentence_transformers import SentenceTransformer

class SentenceTransformersEmbeddingProvider:
    def __init__(self, model_name: str = "nomic-ai/nomic-embed-text-v1.5"):
        self._model = SentenceTransformer(model_name, trust_remote_code=True)
        self._model_name = model_name

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)
        return vectors.tolist()

    @property
    def model_name(self) -> str:
        return self._model_name
```

**Qdrant vector DB:**
```python
# Source: https://python-client.qdrant.tech/
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
import uuid

class QdrantVectorDBProvider:
    def __init__(self, host: str = "localhost", port: int = 6333):
        self._client = QdrantClient(host=host, port=port)

    def ensure_collection(self, collection: str, vector_size: int) -> None:
        if not self._client.collection_exists(collection):
            self._client.create_collection(
                collection_name=collection,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )

    def upsert(self, collection: str, ids: list[str], vectors: list[list[float]], payloads: list[dict]) -> None:
        points = [
            PointStruct(id=str(uuid.uuid4()), vector=v, payload=p)
            for v, p in zip(vectors, payloads)
        ]
        self._client.upsert(collection_name=collection, points=points)

    def search(self, collection: str, query_vector: list[float], limit: int) -> list[dict]:
        results = self._client.query_points(
            collection_name=collection,
            query=query_vector,
            limit=limit,
        )
        return [{"score": r.score, "payload": r.payload} for r in results.points]
```

**Ollama LLM:**
```python
# Source: https://github.com/ollama/ollama-python
import ollama

class OllamaLLMProvider:
    def __init__(self, host: str = "http://localhost:11434", model: str = "llama3.2"):
        self._client = ollama.Client(host=host)
        self._model = model

    def generate(self, prompt: str) -> str:
        response = self._client.generate(model=self._model, prompt=prompt)
        return response.response
```

**In-memory Qdrant (test/mock VectorDB):**
```python
# Source: https://python-client.qdrant.tech/quickstart
from qdrant_client import QdrantClient

class QdrantMemoryVectorDBProvider(QdrantVectorDBProvider):
    def __init__(self):
        # Do NOT call super().__init__() — bypass network connection
        self._client = QdrantClient(":memory:")
```

### Anti-Patterns to Avoid

- **Importing concrete providers at module top-level:** Causes import errors (torch not installed, etc.) even when the mock provider is selected. Use lazy imports inside the factory `if` branches.
- **Using `unittest.mock.MagicMock` as the mock provider:** MagicMock silently accepts any attribute access. A concrete stub class with real method signatures will catch API mismatches at test time.
- **Making providers singletons via module-level globals:** Breaks test isolation. Instantiate fresh providers per request (via `Depends`) or per test fixture.
- **Subclassing `Protocol` in concrete implementations:** Unnecessary. Protocols use structural subtyping — concrete classes satisfy the protocol implicitly.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| In-memory vector store for tests | Custom dict-based fake | `QdrantClient(":memory:")` | The real client handles COSINE math, collection lifecycle, filtering — custom fakes drift from real behavior |
| Embedding model loading | Custom model loader | `SentenceTransformer(model_name)` | Handles tokenization, batching, CUDA/CPU dispatch, normalization |
| LLM HTTP client | Custom requests wrapper | `ollama.Client` | Handles connection pooling, retry, streaming, model pull |
| Configuration loading | Custom env var parser | `os.getenv()` with defaults in factory | Simple enough here; pydantic-settings adds overhead for minimal gain at this phase |

**Key insight:** The Qdrant in-memory client is the most important "don't hand-roll" here — it eliminates a whole class of test brittleness where fake vector stores diverge from the real implementation over time.

---

## Common Pitfalls

### Pitfall 1: `trust_remote_code=True` Requirement for Nomic Models

**What goes wrong:** `SentenceTransformer("nomic-ai/nomic-embed-text-v1.5")` raises a `ValueError` asking for `trust_remote_code=True`.
**Why it happens:** Nomic models use custom model code hosted on Hugging Face that requires explicit trust.
**How to avoid:** Always pass `trust_remote_code=True` when loading nomic models.
**Warning signs:** `ValueError: The repository ... requires you to execute custom code` in logs.

### Pitfall 2: Model Download on First Run in CI

**What goes wrong:** First test run downloads a ~250MB model over the network, causing CI timeouts.
**Why it happens:** sentence-transformers caches to `~/.cache/huggingface/hub/` which doesn't persist across CI runs by default.
**How to avoid:** Two options: (a) use `MockEmbeddingProvider` (returns fixed zero-vectors) for all unit tests; (b) set `HF_HUB_CACHE` env var to a CI-cached directory. Option (a) is recommended for Phase 4 — only integration tests need the real model.
**Warning signs:** Tests pass locally but timeout in CI.

### Pitfall 3: Qdrant Port Conflict in Tests

**What goes wrong:** Tests that create `QdrantClient(host="localhost")` fail if Docker isn't running or port 6333 is unavailable.
**Why it happens:** Tests accidentally use the real provider instead of the in-memory one.
**How to avoid:** All unit tests MUST use `QdrantMemoryVectorDBProvider` (`:memory:` mode). Only integration tests use the real host.
**Warning signs:** `ConnectionRefusedError` during `pytest`.

### Pitfall 4: Qdrant `query_points` vs `search` API Change

**What goes wrong:** Code using `client.search()` (older API) works in older qdrant-client but `query_points()` is the current canonical API in v1.17.x.
**Why it happens:** Qdrant's Python API evolved between 1.6.x and 1.17.x; `search()` still exists but `query_points()` is the recommended call.
**How to avoid:** Use `client.query_points()` (returns `QueryResponse` with `.points` attribute).
**Warning signs:** Deprecation warnings in logs from older `search()` calls.

### Pitfall 5: Protocol `@runtime_checkable` isinstance is Shallow

**What goes wrong:** `isinstance(mock_obj, EmbeddingProvider)` returns `True` even if method signatures are wrong — runtime checks only verify method *names* exist, not signatures.
**Why it happens:** This is the documented behavior of `@runtime_checkable` Protocols in Python.
**How to avoid:** Don't rely on isinstance checks for correctness validation. Use mypy/pyright in CI for static verification. Concrete stub classes give better test-time guarantees than isinstance.
**Warning signs:** Tests pass with a stub that has wrong return types.

### Pitfall 6: Ollama Model Must Be Pulled Before Use

**What goes wrong:** `OllamaLLMProvider.generate()` fails with a 404/model-not-found error when the model hasn't been pulled.
**Why it happens:** Ollama doesn't auto-pull models — they must be pre-downloaded with `ollama pull <model>`.
**How to avoid:** The `MockLLMProvider` avoids this in tests. For integration tests or smoke tests, document that `ollama pull llama3.2` must run first (this is a Phase 5/9 concern, not Phase 4).
**Warning signs:** `ollama._types.ResponseError: model 'llama3.2' not found`.

---

## Code Examples

### Mock Embedding Provider (for unit tests)

```python
# backend/app/providers/embedding/mock.py
class MockEmbeddingProvider:
    """Returns deterministic zero-vectors. Fast, no model download."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        # 768-dim zero vector — matches nomic-embed-text-v1.5 dimensionality
        return [[0.0] * 768 for _ in texts]

    @property
    def model_name(self) -> str:
        return "mock-embedding-model"
```

### Mock LLM Provider (for unit tests)

```python
# backend/app/providers/llm/mock.py
class MockLLMProvider:
    """Returns a fixed string. No Ollama connection needed."""

    def generate(self, prompt: str) -> str:
        return f"[mock response to: {prompt[:40]}]"
```

### Test: Verify Provider Swappability via Pytest Fixture

```python
# backend/tests/providers/test_embedding_provider.py
import pytest
import os
from app.providers.factory import get_embedding_provider
from app.providers.base import EmbeddingProvider


def test_mock_provider_satisfies_protocol(monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "mock")
    provider = get_embedding_provider()
    assert isinstance(provider, EmbeddingProvider)
    result = provider.embed(["hello", "world"])
    assert len(result) == 2
    assert all(isinstance(v, list) for v in result)


def test_embedding_provider_swap_no_code_change(monkeypatch):
    """Swapping provider changes only env var, not calling code."""
    def call_provider(provider: EmbeddingProvider) -> list[list[float]]:
        return provider.embed(["test text"])

    monkeypatch.setenv("EMBEDDING_PROVIDER", "mock")
    result = call_provider(get_embedding_provider())
    assert len(result) == 1
```

### Test: Qdrant In-Memory Provider

```python
# backend/tests/providers/test_vector_db_provider.py
import pytest
from app.providers.vector_db.qdrant_memory import QdrantMemoryVectorDBProvider


@pytest.fixture
def vector_db():
    return QdrantMemoryVectorDBProvider()


def test_upsert_and_search(vector_db):
    vector_db.ensure_collection("test_col", vector_size=4)
    vector_db.upsert(
        collection="test_col",
        ids=["a"],
        vectors=[[1.0, 0.0, 0.0, 0.0]],
        payloads=[{"file": "test.txt"}],
    )
    results = vector_db.search("test_col", query_vector=[1.0, 0.0, 0.0, 0.0], limit=5)
    assert len(results) == 1
    assert results[0]["payload"]["file"] == "test.txt"
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `abc.ABC` + `@abstractmethod` for interfaces | `typing.Protocol` | Python 3.8+ (PEP 544) | No mandatory inheritance; retroactive implementation |
| `client.search()` in qdrant-client | `client.query_points()` | qdrant-client ~1.7.x | Old `search()` still works but is deprecated; new API is more expressive |
| `nomic-ai/nomic-embed-text-v1` | `nomic-ai/nomic-embed-text-v1.5` or `v2-moe` | Early 2025 | v1.5 adds Matryoshka representation (tunable dimension); v2-moe is multilingual MoE |
| `ollama.generate()` module-level function | `ollama.Client(host=...).generate()` | ollama-python 0.2+ | Client object required to target non-default Ollama host (e.g., Docker container) |

**Deprecated/outdated:**
- `abc.ABC` for pure interface definitions (use Protocol instead when no shared implementation is needed)
- `SentenceTransformer.encode()` with `convert_to_tensor=True` then `.numpy()`: use `convert_to_numpy=True` directly

---

## Open Questions

1. **Model dimension for mock vectors**
   - What we know: `nomic-embed-text-v1.5` produces 768-dim vectors
   - What's unclear: If Phase 5 switches to a smaller model (e.g., `all-MiniLM-L6-v2` at 384-dim), mock provider dimension will need updating
   - Recommendation: Document 768-dim as default in MockEmbeddingProvider; make it a constructor argument for flexibility

2. **Singleton vs per-request provider instantiation**
   - What we know: SentenceTransformer model loading is slow (~2-5s); Qdrant client connection has overhead
   - What's unclear: Whether FastAPI `Depends()` (which reinstantiates per request by default) is acceptable for production
   - Recommendation: For Phase 4, use per-request instantiation via `Depends()` for correctness. Phase 5 can introduce `lru_cache` or lifespan-scoped singletons if startup time becomes a concern.

3. **Torch CPU vs GPU installation**
   - What we know: `sentence-transformers` installs torch as a dependency; on Windows CPU-only machines this installs CUDA-capable torch (large)
   - What's unclear: Whether `uv add` will pull the CPU-only torch wheel on the VPS target automatically
   - Recommendation: Flag for Phase 5 (Hardware Profiles). For Phase 4 tests, the mock embedding provider avoids torch entirely in CI.

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest 9.x |
| Config file | `backend/pyproject.toml` `[tool.pytest.ini_options]` testpaths = ["tests"] |
| Quick run command | `uv run --directory backend pytest tests/providers/ -x -q` |
| Full suite command | `uv run --directory backend pytest -x -q` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| INFRA-04a | `EmbeddingProvider` Protocol exists and mock satisfies it | unit | `uv run --directory backend pytest tests/providers/test_embedding_provider.py -x` | Wave 0 |
| INFRA-04b | `LLMProvider` Protocol exists and mock satisfies it | unit | `uv run --directory backend pytest tests/providers/test_llm_provider.py -x` | Wave 0 |
| INFRA-04c | `VectorDBProvider` Protocol exists; in-memory impl upserts/searches | unit | `uv run --directory backend pytest tests/providers/test_vector_db_provider.py -x` | Wave 0 |
| INFRA-04d | Swapping provider requires only env var change (no calling code change) | unit | `uv run --directory backend pytest tests/providers/ -k "swap" -x` | Wave 0 |

### Sampling Rate

- **Per task commit:** `uv run --directory backend pytest tests/providers/ -x -q`
- **Per wave merge:** `uv run --directory backend pytest -x -q`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `backend/tests/providers/__init__.py` — package init
- [ ] `backend/tests/providers/test_embedding_provider.py` — covers INFRA-04a, INFRA-04d
- [ ] `backend/tests/providers/test_llm_provider.py` — covers INFRA-04b
- [ ] `backend/tests/providers/test_vector_db_provider.py` — covers INFRA-04c
- [ ] `backend/app/providers/__init__.py` — package init
- [ ] No additional framework install needed — pytest already in dev dependencies

---

## Sources

### Primary (HIGH confidence)

- PEP 544 — Python Protocol specification: https://peps.python.org/pep-0544/
- Python typing spec (Protocols): https://typing.python.org/en/latest/spec/protocol.html
- qdrant-client PyPI (version 1.17.0): https://pypi.org/project/qdrant-client/
- qdrant-client Python docs: https://python-client.qdrant.tech/
- qdrant-client GitHub: https://github.com/qdrant/qdrant-client
- sentence-transformers PyPI (version 5.2.3): https://pypi.org/project/sentence-transformers/
- sentence-transformers docs: https://sbert.net/
- ollama-python PyPI (version 0.6.1): https://pypi.org/project/ollama/
- ollama-python GitHub: https://github.com/ollama/ollama-python
- nomic-embed-text-v1.5 model card: https://huggingface.co/nomic-ai/nomic-embed-text-v1.5

### Secondary (MEDIUM confidence)

- FastAPI dependency injection docs: https://fastapi.tiangolo.com/tutorial/dependencies/
- Real Python — Python Protocol guide: https://realpython.com/python-protocol/
- Qdrant in-memory mode documentation (verified in client README): https://github.com/qdrant/qdrant-client

### Tertiary (LOW confidence)

- Community pattern for provider/strategy + factory in Python: https://mshaeri.com/blog/design-patterns-i-use-in-external-service-integration-in-python/ (pattern widely corroborated but article not from official source)

---

## Metadata

**Confidence breakdown:**

- Standard stack: HIGH — all versions confirmed via PyPI directly (2026-03-08)
- Architecture: HIGH — Protocol pattern is official Python stdlib; in-memory Qdrant is documented in official client README
- Pitfalls: MEDIUM — model download and Qdrant API version change verified via official sources; singleton vs per-request is reasoning from FastAPI docs behavior

**Research date:** 2026-03-08
**Valid until:** 2026-06-08 (stable ecosystem; sentence-transformers and qdrant-client release frequently but APIs are stable between minors)
