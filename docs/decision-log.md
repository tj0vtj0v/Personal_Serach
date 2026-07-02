# Decision Log

## Purpose

This file tracks architectural and technical decisions that affect multiple modules.

## Decisions

### D-001: Local-first deployment

- **Status:** accepted
- **Decision:** All services run locally via Docker Compose. No cloud dependencies.
- **Rationale:** Handbook content may be sensitive; the prototype should work fully offline.
- **Impact:** All components (embedding model, vector DB, LLM) must support local execution.

### D-002: Chunk-based retrieval as the default

- **Status:** accepted
- **Decision:** Documents are split into chunks before indexing; retrieval operates on chunks, not whole files.
- **Rationale:** Chunk retrieval is more precise and easier to rerank than whole-file retrieval.
- **Impact:** Ingestion and indexing must preserve enough metadata to trace chunk sources.

### D-003: Semantic retrieval with filename boost and reranking

- **Status:** accepted
- **Decision:** pgvector cosine search is the first-stage ranking signal. If the query contains a filename or file path, the score is boosted (+0.5 for exact filename, +0.2 for file path). Chunks below `retrieval.min_relevance_score` are discarded before reranking, and the remaining top candidates are reranked with a local cross-encoder when enabled.
- **Rationale:** Filename hints complement semantic search for known document titles, while cross-encoder reranking gives a more precise final ordering without sending data to an external service.
- **Impact:** Retrieval module must read filenames from chunk metadata during scoring, use the database-side vector search path, and have the configured reranker model cached locally for offline runs.

### D-004: Semantic chunking using sentence similarity

- **Status:** accepted
- **Decision:** Chunks are first created by splitting text where cosine similarity between adjacent sentence embeddings drops below a threshold (default: 0.5). If a chunk exceeds the configured token budget, it is recursively split at the weakest semantic boundary until all parts are small enough.
- **Rationale:** Semantic boundaries produce more coherent chunks than fixed-size windows, while the token-size guard prevents oversized chunks from hurting retrieval and prompt construction.
- **Impact:** Chunking depends on the embedding model and tokenizer, adding startup time. The configured `max_chunk_length` is interpreted as tokens, not characters.

### D-005: pgvector as vector database

- **Status:** accepted
- **Decision:** PostgreSQL 15 with pgvector extension running in Docker.
- **Rationale:** Familiar SQL interface, easy setup via Docker, no separate vector DB to maintain. Supports cosine distance queries natively.
- **Impact:** Must use 384-dimension vectors (matching `all-MiniLM-L6-v2`). `docker-compose.yml` includes a `vectordb` service.

### D-006: all-MiniLM-L6-v2 as embedding model

- **Status:** accepted
- **Decision:** Sentence-transformers `all-MiniLM-L6-v2` with 384-dimensional output.
- **Rationale:** Lightweight, fast, good quality for German/mixed-language content, widely used.
- **Impact:** Embedding dimension is fixed at 384. The database schema (`Vector(384)`) and embedding service are coupled to this dimension.

### D-006b: Local cross-encoder reranker

- **Status:** accepted
- **Decision:** `jinaai/jina-reranker-v2-base-multilingual` is used as the default local reranking model.
- **Rationale:** The corpus and questions may be German or mixed-language. A multilingual cross-encoder can score query/chunk pairs more accurately than the first-stage embedding similarity alone.
- **Impact:** The Docker image preloads the reranker during build. Offline runs require the image to be built once with network access or otherwise supplied with the cached model files.

### D-007: Ollama + gemma4:e2b for answer generation

- **Status:** accepted
- **Decision:** Ollama runs as a Docker Compose service, serving `${PARETO_LLM_MODEL:-gemma4:e2b}` by default. The API container connects to `http://ollama:11434`.
- **Rationale:** Fully local LLM runtime, no cloud API keys needed. Gemma 4 offers good German language support.
- **Impact:** Startup scripts wait for the Compose-managed Ollama service and pull the configured generation model if missing.

### D-008: LibreChat as frontend

- **Status:** accepted
- **Decision:** LibreChat (fork, v0.8.x) as the chat UI, integrated via a custom endpoint and `librechat.yaml`.
- **Rationale:** Ready-made chat interface with model selection, conversation history, and session management. Avoids building a custom UI.
- **Impact:** Requires MongoDB and Meilisearch as supporting services. Adds ~3 containers to the stack.

### D-009: LLM-as-a-Judge with separate evaluation model

- **Status:** accepted
- **Decision:** `gemma4:12b` (larger variant) is used exclusively for quality evaluation, separate from `gemma4:e2b` (generation).
- **Rationale:** Larger models provide more reliable evaluation scores. Separating concerns avoids biasing the judge toward the generator's output style.
- **Impact:** Users must pull two Ollama models. Evaluation requires more VRAM.

### D-010: OpenAI-compatible API format

- **Status:** accepted
- **Decision:** The `pareto-api` exposes `POST /v1/chat/completions` with OpenAI-compatible request/response schemas. It also supports SSE-compatible response framing when LibreChat sends `stream: true`.
- **Rationale:** LibreChat expects this format. Using a standard format makes it easy to swap the frontend later.
- **Impact:** `src/api/service.py` formats responses with the OpenAI chat completion schema. Streaming is not token-by-token; the current HTTP handler waits for the full generated answer and then sends it as SSE chunks.

### D-011: API key validation is not implemented

- **Status:** accepted (known limitation)
- **Decision:** The `librechat.yaml` configures an `apiKey` ("pareto-test"), but the backend never validates it.
- **Rationale:** Prototype stage - simplicity over security.
- **Impact:** Any container in the Docker network can call the RAG pipeline.
