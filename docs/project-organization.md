# Project Organization

## Repository

```
pareto4proc2/          # Root: Docker orchestration, scripts, config
|-- src/               # Python application code
|-- docs/              # Documentation
|-- pareto_docs/       # Source documents (PDF/DOCX) to index
|-- LibreChat/         # Git submodule: LibreChat fork
|-- docker-compose.yml # Multi-service orchestration
|-- docker-compose.offline.yml # Offline orchestration without ollama-pull
|-- Dockerfile         # pareto-api container build
|-- app_config.json    # RAG config for indexing, retrieval, and generation
|-- librechat.yaml     # LibreChat custom endpoint registration
|-- start.sh           # Linux startup
|-- start_offline.sh   # Linux offline startup
|-- stop.sh            # Linux shutdown
|-- start.ps1          # Windows startup (PowerShell)
|-- start_offline.ps1  # Windows offline startup (PowerShell)
`-- stop.ps1           # Windows shutdown (PowerShell)
```

## Module Ownership

The implementation is organised into independent Python modules under `src/`:

| Module | Responsibility |
|--------|---------------|
| `src/common/` | Shared data types, app config, embedding service |
| `src/ingestion/` | PDF/DOCX text extraction and normalisation |
| `src/indexing/` | Semantic chunking, embedding, database writes |
| `src/database/` | pgvector ORM model, repository, session management |
| `src/retrieval/` | Vector search, relevance filtering, filename boosting, local reranking |
| `src/generation/` | Prompt construction from retrieved chunks and Ollama LLM calls |
| `src/api/` | HTTP server, LibreChat-compatible endpoint |
| `src/evaluation/` | Retrieval and generation quality evaluation |

## Execution Phases

The project was built in five phases:

### Phase 1: Baseline Alignment
- Architecture and module split confirmed
- Shared data contracts defined (`common/datatypes.py`)
- Initial technology choices made (pgvector, Ollama, all-MiniLM-L6-v2, local cross-encoder reranking)

### Phase 2: Core Pipeline Foundation
- PDF and DOCX ingestion implemented (`src/ingestion/`)
- Semantic chunking and indexing implemented (`src/indexing/`)
- pgvector database schema and repository implemented (`src/database/`)

### Phase 3: Question-Answering Flow
- Vector retrieval with filename boosting and local cross-encoder reranking implemented (`src/retrieval/`)
- Grounded answer generation via Ollama implemented (`src/generation/`)
- HTTP API with LibreChat integration implemented (`src/api/`)

### Phase 4: Evaluation and Stabilisation
- Retrieval and generation evaluation CLI implemented (`src/evaluation/`)
- LLM-as-a-Judge scoring with `gemma4:12b` implemented
- Batch evaluation from CSV question files

### Phase 5: Finalisation
- Docker Compose orchestration for all services
- Scheduled indexing worker (`pareto-indexer`)
- Start/stop scripts for Linux and Windows
- Project documentation
- LibreChat integration via custom endpoint

## Deliverables per Module

Each module provides:
- Working implementation
- Clear interfaces for integration with other modules
- All source code is in `src/` with the exception of the LibreChat submodule
