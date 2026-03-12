# Phase 13: Text Search, Query Pipeline & Frontend Wiring - Research

**Researched:** 2026-03-12
**Domain:** Qdrant hybrid search, CrossEncoder reranking, FastAPI SSE streaming, Ollama async, SvelteKit live API wiring
**Confidence:** HIGH

## Summary

Phase 13 is the "make it real" phase — it removes all stub data and wires every frontend component to live backend responses. The backend work divides into three areas: (1) a hybrid search query pipeline using Qdrant's RRF fusion of dense + BM25 vectors, followed by CrossEncoder reranking, (2) an SSE streaming endpoint that proxies real Ollama LLM responses (dual-perspective), and (3) a relevance gate that falls back to web search when the top score is below threshold. The frontend work is a systematic replacement of all STUB_RESULTS / STUB_ANSWER references in six Svelte components and three route files, replacing them with real `fetch()` calls to the new search and SSE endpoints. A directory-manager page (new route) wires the existing admin sources CRUD and the existing `/api/index/*` endpoints into a UI.

The codebase already has everything needed: `EmbedPipeline` knows the collection schema and `SparseTextEmbedding("Qdrant/bm25")`, the `OllamaLLMProvider` exists (sync only — needs async upgrade), `PermissionFilteredQuery` is ready for Phase 13 injection, and all source/indexer API endpoints are live. No new dependencies are needed for the core query path; `sse-starlette` or FastAPI's built-in `EventSourceResponse` (added in FastAPI 0.115+) handles streaming.

**Primary recommendation:** Build a `QueryService` in `backend/app/query/` that owns the five-step pipeline (embed query → hybrid prefetch → RRF fusion → CrossEncoder rerank → context assembly), a new `query` router that exposes `POST /api/search` and `GET /api/search/stream`, then replace all stub references in the frontend one component at a time.

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|-----------------|
| QURY-01 | Hybrid search: dense + BM25 + RRF fusion + CrossEncoder reranking over top-20 candidates | Qdrant `query_points` with `Prefetch` + `FusionQuery(RRF)` + `CrossEncoder.rank()` |
| QURY-02 | Relevance gate: fall back to web search when local score < threshold | Top result score check after rerank; `requests.get(SEARXNG_URL)` or DuckDuckGo JSON API fallback |
| QURY-03 | LLM context assembly: full file or ±5 pages around matched chunk + first/last 5 pages | Read file from disk at query time; use `chunk_metadata["page"]` from payload to slice |
| QURY-04 | Dual-perspective LLM answers streamed via SSE from real Ollama | `ollama.AsyncClient.generate(stream=True)` proxied through FastAPI `EventSourceResponse` |
| UI-01 | All stub/mock data removed from SvelteKit UI | Delete `stub-data.ts`; replace every `STUB_*` import with API calls |
| UI-02 | Search results show real files from Qdrant index | `POST /api/search` returns `SearchResult[]` from `QueryService` |
| UI-03 | LLM answer panel streams real Ollama responses | `GET /api/search/stream?q=...` SSE endpoint consumed by `AnswerPanel` with `EventSource` |
| UI-04 | User can add, edit, remove source paths from directory manager | New `/directories` route calling `POST/DELETE /api/admin/sources` |
| UI-05 | User can trigger index run and see live per-source progress | `POST /api/index/run/{source_id}` + polling `GET /api/index/status` |
| UI-08 | Clicking a result opens file folder in Windows Explorer | `POST /api/open-folder` calls `subprocess.run(["explorer.exe", path])` on backend |
| UI-09 | Filter panel wired to real source paths and file types from index | `GET /api/search/facets` queries DB for distinct source paths + mime types |
</phase_requirements>

---

## Standard Stack

### Core (already installed — no new installs needed for query pipeline)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| qdrant-client[fastembed] | >=1.17.0 (pinned in pyproject.toml) | Hybrid `query_points` with `Prefetch`, `FusionQuery`, `MatchAny` payload filter | Already present; `Modifier.IDF` and collection schema already configured by `EmbedPipeline` |
| fastembed `SparseTextEmbedding` | bundled with qdrant-client[fastembed] | Generate BM25 sparse query vector at search time | Same model used at index time (`Qdrant/bm25`) — must match |
| sentence-transformers | >=5.2.3 (pinned) | `CrossEncoder.rank()` for reranking top-20 candidates | Already installed; `ms-marco-MiniLM-L6-v2` (~85 MB) is the standard MS MARCO reranker |
| ollama | >=0.6.1 (pinned) | `AsyncClient.generate(stream=True)` for real LLM streaming | Already present; only needs async upgrade |
| fastapi[standard] | >=0.135.0 (pinned) | `EventSourceResponse` + `ServerSentEvent` from `fastapi.sse` (added in FastAPI 0.115) | Built-in; no extra SSE library needed |

### Supporting (new dependency — one addition)

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| httpx | >=0.27 (FastAPI standard already pulls this) | Async HTTP for web-search fallback (DuckDuckGo instant-answer JSON or SearXNG) | Only used in QURY-02 fallback path |

**No new `pip install` needed.** `httpx` is already present via `fastapi[standard]`. `sentence-transformers` is already present.

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `fastapi.sse.EventSourceResponse` | `sse-starlette` | `sse-starlette` was the pre-0.115 workaround; FastAPI now has native SSE — use the built-in |
| `CrossEncoder.rank()` | Qdrant built-in `RrfQuery` only | RRF alone is good but CrossEncoder adds ~30-50% NDCG improvement on passage retrieval |
| DuckDuckGo JSON fallback | SearXNG container | SearXNG requires another Docker service; DDG `ddgs` package or direct JSON endpoint is simpler for Phase 13 |

---

## Architecture Patterns

### Recommended Module Structure

```
backend/app/query/
├── __init__.py
├── service.py      # QueryService: 5-stage pipeline
├── context.py      # LLM context assembly (QURY-03)
└── router.py       # POST /search, GET /search/stream, GET /search/facets, POST /open-folder

backend/tests/query/
├── __init__.py
├── conftest.py
├── test_service.py
├── test_context.py
└── test_router.py

frontend/src/routes/
├── +page.svelte           # REWRITE: remove STUB_RESULTS, wire to /api/search
├── directories/
│   └── +page.svelte       # NEW: source path CRUD + index trigger
└── lib/
    ├── api.ts             # NEW: typed fetch helpers (search, stream, facets, openFolder)
    └── components/
        ├── AnswerPanel.svelte      # REWRITE: EventSource replacing stub animation
        ├── DualAnswerLayout.svelte # REWRITE: pass real SSE streams
        ├── FilterPanel.svelte      # REWRITE: populate from /api/search/facets
        └── ResultCard.svelte       # MINOR EDIT: add "Open Folder" button
```

### Pattern 1: Hybrid Query with RRF + Payload Filter

**What:** Single `query_points` call with two `Prefetch` clauses (dense + BM25 sparse), merged via `FusionQuery(RRF)`, filtered to allowed source IDs.
**When to use:** Every text search request.

```python
# Source: https://qdrant.tech/documentation/concepts/hybrid-queries/
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Prefetch, FusionQuery, Fusion,
    Filter, FieldCondition, MatchAny,
    SparseVector,
)
from fastembed import SparseTextEmbedding

def hybrid_search(
    client: QdrantClient,
    dense_vec: list[float],
    sparse_model: SparseTextEmbedding,
    query_text: str,
    allowed_source_ids: list[int],
    top_k: int = 20,
) -> list[dict]:
    sparse_result = list(sparse_model.embed([query_text]))[0]
    payload_filter = Filter(
        must=[
            FieldCondition(
                key="source_id",
                match=MatchAny(any=allowed_source_ids),
            )
        ]
    ) if allowed_source_ids else None

    results = client.query_points(
        collection_name="text_chunks",
        prefetch=[
            Prefetch(
                query=SparseVector(
                    indices=sparse_result.indices.tolist(),
                    values=sparse_result.values.tolist(),
                ),
                using="bm25",
                limit=top_k,
                filter=payload_filter,
            ),
            Prefetch(
                query=dense_vec,
                using="dense",
                limit=top_k,
                filter=payload_filter,
            ),
        ],
        query=FusionQuery(fusion=Fusion.RRF),
        limit=top_k,
    )
    return [{"score": r.score, "payload": r.payload} for r in results.points]
```

**Critical notes:**
- The collection uses named vectors `"dense"` and `"bm25"` — not the default unnamed vector. Must use `using=` in Prefetch.
- `Modifier.IDF` was set at collection creation — do not recreate the collection or the BM25 scoring degrades silently.
- `allowed_source_ids` comes from `PermissionFilteredQuery.allowed_source_ids` (already built in Phase 10).

### Pattern 2: CrossEncoder Reranking

**What:** After RRF returns top-20 candidates, re-score each (query, snippet) pair with a cross-encoder. Requires re-reading snippet text from disk (INDX-02 means no text in payload).
**When to use:** After every hybrid search, on the top-20 RRF results.

```python
# Source: https://sbert.net/docs/cross_encoder/usage/usage.html
from sentence_transformers import CrossEncoder

_reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L6-v2")

def rerank(query: str, candidates: list[dict]) -> list[dict]:
    """candidates: list of {"score": float, "payload": dict, "snippet": str}"""
    pairs = [(query, c["snippet"]) for c in candidates]
    ranks = _reranker.rank(query, [c["snippet"] for c in candidates])
    # ranks: [{"score": float, "corpus_id": int}, ...] sorted by score desc
    return [candidates[r["corpus_id"]] | {"rerank_score": r["score"]} for r in ranks]
```

**Critical note:** `CrossEncoder` loads the model on first construction (~85 MB download). Cache as a module-level singleton or FastAPI `lifespan` dependency — do NOT construct per-request.

**Snippet retrieval:** Since payload has no raw text (INDX-02), the service must re-read the file from disk using `payload["file_path"]` and `payload["chunk_index"]` to extract the relevant chunk text before reranking. Use `ExtractorDispatcher` or a lightweight re-read via `pathlib.read_text()` sliced by chunk boundaries.

### Pattern 3: Relevance Gate (QURY-02)

**What:** After reranking, check `candidates[0]["rerank_score"]`. If below threshold, skip LLM answer and return web search fallback results.
**When to use:** Before assembling LLM context.

```python
RELEVANCE_THRESHOLD = 0.3  # From STATE.md: empirical starting point, tune after real data

def is_relevant(reranked: list[dict]) -> bool:
    if not reranked:
        return False
    return reranked[0]["rerank_score"] > RELEVANCE_THRESHOLD
```

Web fallback: Use DuckDuckGo's instant-answer API (`https://api.duckduckgo.com/?q={query}&format=json`) or the `duckduckgo-search` PyPI package. Keep it simple — just return web URLs and titles as fallback results; no LLM answer.

### Pattern 4: FastAPI SSE Streaming (QURY-04)

**What:** Stream Ollama LLM token-by-token to the client using FastAPI's native SSE support.

```python
# Source: https://fastapi.tiangolo.com/tutorial/server-sent-events/
import ollama
from fastapi.sse import EventSourceResponse, ServerSentEvent
from collections.abc import AsyncIterable

async def stream_llm_answer(prompt: str, model: str) -> AsyncIterable[ServerSentEvent]:
    client = ollama.AsyncClient(host=os.getenv("OLLAMA_HOST", "http://localhost:11434"))
    async for chunk in await client.generate(model=model, prompt=prompt, stream=True):
        token = chunk.get("response", "")
        if token:
            yield ServerSentEvent(data=token, event="token")
    yield ServerSentEvent(raw_data="[DONE]", event="done")

@router.get("/search/stream", response_class=EventSourceResponse)
async def search_stream(
    q: str,
    pfq: Annotated[PermissionFilteredQuery, Depends()],
) -> AsyncIterable[ServerSentEvent]:
    # Run search sync in thread pool (Qdrant client is synchronous)
    results = await run_in_threadpool(query_service.search, q, pfq.allowed_source_ids)
    prompt_a = build_prompt_perspective_a(q, results)
    async for event in stream_llm_answer(prompt_a, model):
        yield event
```

**Critical:** Qdrant's Python client is synchronous. Wrap all `client.query_points()` calls in `fastapi.concurrency.run_in_threadpool` inside async endpoints to avoid blocking the event loop.

### Pattern 5: SvelteKit SSE Consumer

**What:** Use the browser's native `EventSource` API in a Svelte `$effect` to consume the streaming endpoint.

```typescript
// frontend/src/lib/components/AnswerPanel.svelte
let displayed = $state('');

$effect(() => {
  if (!query) return;
  displayed = '';
  const es = new EventSource(`/api/search/stream?q=${encodeURIComponent(query)}`);
  es.addEventListener('token', (e) => { displayed += e.data; });
  es.addEventListener('done', () => es.close());
  return () => es.close();
});
```

**Note:** `EventSource` only supports GET and cannot send headers, so authentication must pass via cookie (which the existing `hooks.server.ts` JWT-cookie pattern already provides).

### Pattern 6: LLM Context Assembly (QURY-03)

**What:** Re-read file content at query time; use full file if it fits in context window, otherwise ±5 pages around matched chunk plus first/last 5 pages.

```python
# backend/app/query/context.py
MAX_CONTEXT_TOKENS = 8000  # Conservative — most Ollama models support 8K+

def assemble_context(file_path: str, chunk_meta: dict, full_text: str) -> str:
    import tiktoken
    enc = tiktoken.get_encoding("cl100k_base")
    tokens = enc.encode(full_text)
    if len(tokens) <= MAX_CONTEXT_TOKENS:
        return full_text
    # Chunk-relative windowing
    page = chunk_meta.get("page", 0)
    # Reconstruct per-page boundaries and return ±5 pages + first/last 5
    ...
```

**Note:** `tiktoken` is already installed (in pyproject.toml). Full file re-read uses `pathlib.Path(file_path).read_text(errors="replace")` — fast for typical document sizes. PDFs require re-extracting via `ExtractorDispatcher` (already available).

### Anti-Patterns to Avoid

- **Re-constructing CrossEncoder per request:** Costs 2-4 seconds on first call. Use module-level singleton.
- **Storing raw text in Qdrant payload:** Violates INDX-02 and was enforced with a runtime assertion in `EmbedPipeline.upsert_chunk`. Do not work around this.
- **Using unnamed vector in query_points:** The collection uses named vectors `"dense"` and `"bm25"`. Omitting `using=` will silently search the wrong vector and return garbage results.
- **Blocking the FastAPI event loop with Qdrant client:** The `qdrant-client` sync API blocks — always use `run_in_threadpool` in async endpoints.
- **Using `file://` href for open-folder (UI-08):** Browsers block `file://` protocol navigation. Use `POST /api/open-folder` → `subprocess.run(["explorer.exe", "/select,", path])` backend call instead.
- **EventSource with Authorization header:** EventSource API ignores custom headers. JWT must travel as a cookie, which the existing auth pattern already does.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| BM25 sparse query vector | Custom tokenizer | `SparseTextEmbedding("Qdrant/bm25")` from fastembed | Must use the same model as index time or scores are incompatible |
| RRF score fusion | Custom rank merging | `FusionQuery(fusion=Fusion.RRF)` in qdrant-client | Already battle-tested; handles tie-breaking and score normalization |
| Passage reranking | Custom similarity scorer | `CrossEncoder("cross-encoder/ms-marco-MiniLM-L6-v2")` from sentence-transformers | Trained on MS MARCO; handles subtle query-passage relevance |
| SSE keep-alive / reconnect | Custom HTTP chunked encoding | `fastapi.sse.EventSourceResponse` | Handles `Cache-Control`, `X-Accel-Buffering`, auto keep-alive pings |
| Token counting for context window | Character estimation | `tiktoken` (already installed) | Accurate BPE token counting; `cl100k_base` encoding works for all Ollama models |

**Key insight:** The Qdrant hybrid query (RRF fusion + payload filter) can replace what would otherwise be a complex multi-step: separate dense search, separate sparse search, merge results, apply access control. One `query_points` call with `Prefetch` does all of this atomically and efficiently.

---

## Common Pitfalls

### Pitfall 1: Wrong vector name in Prefetch
**What goes wrong:** `query_points` returns empty results or wrong scores.
**Why it happens:** The collection uses named vectors (`"dense"`, `"bm25"`), not the default unnamed vector. Omitting `using="dense"` silently queries a nonexistent default vector.
**How to avoid:** Always specify `using="dense"` and `using="bm25"` in Prefetch clauses. Add a test that verifies nonempty results with a known indexed document.
**Warning signs:** Empty results even when documents are indexed.

### Pitfall 2: BM25 filter applied at wrong level
**What goes wrong:** Source-scoped filtering doesn't work — users see results from sources they don't have access to.
**Why it happens:** The `filter` parameter must be on each `Prefetch` clause, not on the outer `query_points` call. The outer call's filter parameter is ignored when using `prefetch`.
**How to avoid:** Pass `filter=payload_filter` inside each `Prefetch(...)` constructor, not to the outer `query_points(filter=...)`.
**Warning signs:** All users see all results regardless of source grant.

### Pitfall 3: CrossEncoder model loaded per request
**What goes wrong:** First request takes 4+ seconds; RAM grows.
**Why it happens:** `CrossEncoder(...)` constructor downloads and loads 85 MB model weights.
**How to avoid:** Instantiate `CrossEncoder` once in `QueryService.__init__` or at module load.

### Pitfall 4: Blocking Qdrant calls in async endpoint
**What goes wrong:** All SSE streams stall when one search is running.
**Why it happens:** `qdrant_client.QdrantClient` is synchronous and blocks the asyncio event loop.
**How to avoid:** Use `from fastapi.concurrency import run_in_threadpool; result = await run_in_threadpool(sync_fn, args)`.

### Pitfall 5: INDX-02 — no text in payload at query time
**What goes wrong:** CrossEncoder has no text to rerank; returns garbage scores.
**Why it happens:** `EmbedPipeline` enforces "no raw text in payload" (INDX-02). Payload contains only `file_path`, `chunk_index`, `mime_type`, `source_id`, `file_id`, `chunk_metadata`.
**How to avoid:** Re-read text from disk using `file_path` + `chunk_index`. For plaintext/code use `pathlib.read_text()`; for PDFs re-extract via `ExtractorDispatcher.extract(path).chunks[chunk_index].text`.

### Pitfall 6: EventSource cannot send JWT in Authorization header
**What goes wrong:** SSE stream endpoint returns 401 on all requests.
**Why it happens:** Browser `EventSource` API only sends cookies, not custom headers.
**How to avoid:** The existing `hooks.server.ts` pattern already passes JWT as a cookie (`access_token`). The FastAPI SSE endpoint must call `get_current_user` via cookie extraction, not `Bearer` header. Confirm `get_current_user` dependency already supports cookie-based auth (check `auth/dependencies.py`).

### Pitfall 7: `explorer.exe /select,` path format
**What goes wrong:** Windows Explorer opens to wrong location or errors.
**Why it happens:** The `/select,` argument (note comma directly after) requires a file path, not a folder path. To open the folder containing the file, pass the full file path with `/select,`.
**How to avoid:** Use `subprocess.run(["explorer.exe", "/select,", str(file_path)], check=False)`. Use `check=False` — explorer.exe returns non-zero on some Windows versions even when successful.

---

## Code Examples

### Verified: Full hybrid search call

```python
# Source: https://qdrant.tech/documentation/concepts/hybrid-queries/ (verified 2026-03-12)
results = client.query_points(
    collection_name="text_chunks",
    prefetch=[
        Prefetch(
            query=SparseVector(indices=sparse.indices.tolist(), values=sparse.values.tolist()),
            using="bm25",
            limit=20,
            filter=Filter(must=[FieldCondition(key="source_id", match=MatchAny(any=allowed_ids))]),
        ),
        Prefetch(
            query=dense_vec,
            using="dense",
            limit=20,
            filter=Filter(must=[FieldCondition(key="source_id", match=MatchAny(any=allowed_ids))]),
        ),
    ],
    query=FusionQuery(fusion=Fusion.RRF),
    limit=20,
)
```

### Verified: CrossEncoder reranking

```python
# Source: https://sbert.net/docs/cross_encoder/usage/usage.html (verified 2026-03-12)
from sentence_transformers import CrossEncoder
model = CrossEncoder("cross-encoder/ms-marco-MiniLM-L6-v2")
ranks = model.rank(query, [c["snippet"] for c in candidates])
# ranks[i] = {"score": float, "corpus_id": int}
```

### Verified: FastAPI SSE endpoint

```python
# Source: https://fastapi.tiangolo.com/tutorial/server-sent-events/ (verified 2026-03-12)
from fastapi.sse import EventSourceResponse, ServerSentEvent

@router.post("/search/stream", response_class=EventSourceResponse)
async def stream_answer(body: SearchRequest) -> AsyncIterable[ServerSentEvent]:
    async for chunk in await ollama.AsyncClient().generate(
        model=model_name, prompt=prompt, stream=True
    ):
        yield ServerSentEvent(data=chunk.get("response", ""), event="token")
    yield ServerSentEvent(raw_data="[DONE]", event="done")
```

### Verified: Windows Explorer open folder

```python
# Source: https://gist.github.com/MattWoodhead/8acd76c7bda55031e12b8cf3ceeb7c3b (verified 2026-03-12)
import subprocess
subprocess.run(["explorer.exe", "/select,", str(file_path)], check=False)
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Separate dense + sparse search then manual merge | `query_points` with `Prefetch` + `FusionQuery(RRF)` | Qdrant 1.10 (Universal Query API) | Single atomic call; filter applied inside each prefetch |
| `sse-starlette` third-party library | `fastapi.sse.EventSourceResponse` built-in | FastAPI 0.115 | No extra dependency; matches project's FastAPI >=0.135 pin |
| `ollama.Client.generate()` (sync only) | `ollama.AsyncClient.generate(stream=True)` | ollama-python 0.2+ | Enables true async streaming without blocking the event loop |
| `CrossEncoder.predict()` on pairs | `CrossEncoder.rank()` on a list | sentence-transformers 2.x | Returns ranked list directly; cleaner API |

**Deprecated/outdated:**
- `client.search()` (old Qdrant single-vector API): Replaced by `client.query_points()` for all search types including hybrid.
- Manual RRF implementation: The qdrant-client handles this server-side.

---

## Open Questions

1. **Snippet re-read strategy for CrossEncoder**
   - What we know: Payload has no raw text (INDX-02). `chunk_index` and `file_path` are in payload.
   - What's unclear: For large PDFs, re-extracting all chunks to get one snippet is slow. A lightweight approach using only `chunk_metadata["page"]` + `fitz.open()` to read one page would be faster.
   - Recommendation: For the Phase 13 implementation, use `ExtractorDispatcher.extract(path).chunks[chunk_index].text` as the correct path. Optimize in Phase 18 if benchmarks show latency issues.

2. **Dual-perspective prompt design (QURY-04)**
   - What we know: The frontend has two `AnswerPanel` slots — "AI Summary" and "AI Summary (Alt)".
   - What's unclear: Whether the two perspectives should be two separate Ollama calls (parallel) or a single call with structured output.
   - Recommendation: Two independent `POST /api/search/stream?perspective=a` and `perspective=b` SSE streams from the frontend; each triggers a separate `ollama.AsyncClient.generate()` call. Prompts differ: perspective A focuses on relevance; perspective B on chronological/provenance.

3. **Web search fallback implementation (QURY-02)**
   - What we know: Threshold 0.3 is empirical starting point from STATE.md.
   - What's unclear: Which fallback API to use without another Docker container.
   - Recommendation: DuckDuckGo instant-answer JSON endpoint (`https://api.duckduckgo.com/?q=...&format=json&no_html=1`) requires no API key. Return top 5 web results as fallback `SearchResult` items with `source: "web"` flag. No LLM answer generated for fallback results.

4. **JWT cookie vs. header for SSE (UI-03)**
   - What we know: `EventSource` API cannot set custom headers.
   - What's unclear: Whether current `get_current_user` dependency reads from cookie or only `Authorization: Bearer`.
   - Recommendation: Check `backend/app/auth/dependencies.py` at plan time. If it only reads headers, add cookie fallback: `token = request.cookies.get("access_token")` before raising 401.

---

## Validation Architecture

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest >=9.0.2 (backend), vitest ^4.0.18 (frontend) |
| Config file | `backend/pyproject.toml` `[tool.pytest.ini_options]`, `frontend/vite.config.ts` |
| Quick run command | `cd backend && python -m pytest tests/query/ -x -q` |
| Full suite command | `cd backend && python -m pytest -x -q && cd ../frontend && npx vitest run` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| QURY-01 | Hybrid search returns ranked results with source filter | unit | `pytest tests/query/test_service.py::test_hybrid_search_returns_ranked_results -x` | Wave 0 |
| QURY-01 | RRF fusion with CrossEncoder reranking produces correct ordering | unit | `pytest tests/query/test_service.py::test_reranking_orders_by_relevance -x` | Wave 0 |
| QURY-02 | Low-score results trigger web fallback | unit | `pytest tests/query/test_service.py::test_relevance_gate_triggers_fallback -x` | Wave 0 |
| QURY-03 | Full file used when under token limit; windowed context when over | unit | `pytest tests/query/test_context.py::test_context_assembly_full_fit -x` | Wave 0 |
| QURY-03 | Large file returns ±5 pages + first/last 5 pages | unit | `pytest tests/query/test_context.py::test_context_assembly_windowed -x` | Wave 0 |
| QURY-04 | SSE endpoint yields token events from Ollama stream | unit | `pytest tests/query/test_router.py::test_search_stream_yields_sse_events -x` | Wave 0 |
| UI-01 | No STUB_* imports anywhere in frontend src | smoke | `grep -r "STUB_" frontend/src/ \|\| echo "clean"` | manual check |
| UI-02 | ResultCard renders real API data with file path and snippet | unit | `npx vitest run src/tests/ResultCard.test.ts` | Existing (update) |
| UI-03 | AnswerPanel connects EventSource and renders streamed tokens | unit | `npx vitest run src/tests/AnswerPanel.test.ts` | Existing (rewrite) |
| UI-04 | Directory manager page renders source list from API | unit | `npx vitest run src/tests/DirectoryManager.test.ts` | Wave 0 |
| UI-08 | Open-folder endpoint calls subprocess with correct path | unit | `pytest tests/query/test_router.py::test_open_folder_calls_explorer -x` | Wave 0 |
| UI-09 | FilterPanel receives facets from API and renders them | unit | `npx vitest run src/tests/FilterPanel.test.ts` | Existing (update) |

### Sampling Rate

- **Per task commit:** `cd backend && python -m pytest tests/query/ -x -q`
- **Per wave merge:** `cd backend && python -m pytest -x -q && cd ../frontend && npx vitest run`
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `backend/tests/query/__init__.py` — test package marker
- [ ] `backend/tests/query/conftest.py` — shared fixtures (mock Qdrant client, mock CrossEncoder, mock Ollama)
- [ ] `backend/tests/query/test_service.py` — 6 skipped stubs for QURY-01, QURY-02
- [ ] `backend/tests/query/test_context.py` — 2 skipped stubs for QURY-03
- [ ] `backend/tests/query/test_router.py` — 3 skipped stubs for QURY-04, UI-08
- [ ] `frontend/src/tests/DirectoryManager.test.ts` — 2 skipped stubs for UI-04, UI-05

---

## Sources

### Primary (HIGH confidence)

- [Qdrant Hybrid Queries documentation](https://qdrant.tech/documentation/concepts/hybrid-queries/) — Prefetch, FusionQuery, RRF, named vector usage
- [Qdrant Filtering documentation](https://qdrant.tech/documentation/concepts/filtering/) — MatchAny, FieldCondition, Filter must clause
- [FastAPI SSE documentation](https://fastapi.tiangolo.com/tutorial/server-sent-events/) — EventSourceResponse, ServerSentEvent, POST SSE pattern
- [Sentence Transformers CrossEncoder usage](https://sbert.net/docs/cross_encoder/usage/usage.html) — CrossEncoder.rank() return format

### Secondary (MEDIUM confidence)

- [Ollama Python streaming](https://deepwiki.com/ollama/ollama-python/4.6-streaming-responses) — AsyncClient.generate(stream=True) pattern — verified against official ollama/ollama-python repo
- [Qdrant hybrid search reranking tutorial](https://qdrant.tech/documentation/advanced-tutorials/reranking-hybrid-search/) — CrossEncoder on top of Qdrant results
- [Windows Explorer /select, subprocess](https://gist.github.com/MattWoodhead/8acd76c7bda55031e12b8cf3ceeb7c3b) — Platform-specific; verified against Python subprocess docs

### Tertiary (LOW confidence — flag for validation)

- DuckDuckGo instant-answer JSON API (`https://api.duckduckgo.com/?format=json`) — undocumented/unofficial endpoint; test before using in QURY-02 fallback

---

## Metadata

**Confidence breakdown:**

- Standard stack: HIGH — all core libraries already installed and version-pinned in pyproject.toml; verified against project code
- Architecture: HIGH — hybrid query pattern verified against official Qdrant docs; SSE pattern verified against official FastAPI docs
- Pitfalls: HIGH — named-vector trap and payload-filter placement verified against Qdrant collection schema in `EmbedPipeline`; INDX-02 contract verified in source code
- Validation: HIGH — test infrastructure (pytest, vitest, conftest pattern) verified from existing Phase 12 test files

**Research date:** 2026-03-12
**Valid until:** 2026-04-12 (stable libraries; Qdrant client API is stable since 1.10)
