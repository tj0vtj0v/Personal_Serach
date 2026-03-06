# PersonalSearch

## What This Is

A modular, self-hosted RAG-based search system that indexes all personal files across drives (documents, code, images, spreadsheets, etc.) and provides an intelligent search interface powered by a local LLM. It extracts text via OCR/conventional methods, embeds content locally, supports face-based image lookup, and falls back to web search when local files don't cover the query. Designed for a small team with deployment flexibility across Windows PC, Jetson Xavier, or VPS.

## Core Value

Find any file or piece of information across all your drives instantly through natural language, with full source traceability and visual context — without relying on cloud services.

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] Scheduled indexing workflow that crawls all configured drives/paths
- [ ] Smart file filtering (exclude git, IDE, Python cache, and other auto-generated files)
- [ ] Local embedding of file content (text, code, documents, spreadsheets, presentations)
- [ ] OCR extraction for images and PDFs
- [ ] Lightweight database storing chunk embeddings with file path references (not file content)
- [ ] Incremental updates: re-chunk/re-embed new or modified files, remove deleted ones
- [ ] Custom web search UI with filters (folder, filename, date range)
- [ ] Query embedding and nearest-neighbor retrieval with reranking
- [ ] Relevance evaluation — assess if retrieved chunks sufficiently answer the query
- [ ] Web/online LLM fallback when local retrieval is insufficient (triggered before answer generation)
- [ ] Full file content passed to local LLM with filename, path, and file type metadata
- [ ] Two perspective answers generated per query (different angles/interpretations)
- [ ] Inline image thumbnails in search results
- [ ] Multimodal LLM support for visual reasoning about retrieved images
- [ ] Source paths always included in responses
- [ ] Face recognition: tag known people by name, search by uploading a face photo
- [ ] Basic authentication for small team access
- [ ] Modular source connectors (local filesystem first, extensible to SharePoint, Confluence, Google Drive)
- [ ] Containerized/portable deployment (Windows, Jetson Xavier, VPS)
- [ ] Remote access via SSH or web

### Out of Scope

- Video content indexing — high storage/compute cost, not needed now
- Real-time file watching — scheduled scans are sufficient for now
- Multi-tenant permission isolation — small trusted team, basic auth is enough
- Mobile app — web UI accessible from any device
- Building a custom LLM — using existing local models via Ollama or alternatives

## Context

- Primary hardware: Windows PC with RTX 4070 Ti (12GB VRAM), Jetson Xavier, or VPS
- LLM inference: flexible — Ollama, vLLM, llama.cpp, or similar local serving
- File count: tens of thousands (10K-100K range) across multiple drives
- Future extensibility: cloud source connectors (SharePoint, Confluence, Google Drive)
- Face recognition requires face embedding pipeline (e.g., InsightFace, dlib) separate from text embeddings
- Images need both OCR text extraction AND visual embedding for multimodal search

## Constraints

- **Local-first**: All embedding and core search must work offline without cloud dependencies
- **Lightweight storage**: Store embeddings + file references, not file content in DB
- **Hardware range**: Must run on both 4070 Ti (12GB) and Jetson Xavier (constrained)
- **Modularity**: Source connectors, embedding models, and LLM backends must be swappable
- **Scalability**: Architecture must support adding new file sources and deployment targets without rewrites

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Local embedding over cloud APIs | Privacy, offline capability, no recurring costs | — Pending |
| Scheduled indexing over file watcher | Simpler, reliable across OS/drives, sufficient for use case | — Pending |
| Custom web UI over Open WebUI | Tailored search UX with filters, face search, dual answers | — Pending |
| Two-perspective answer generation | Surfaces different interpretations, reduces tunnel vision | — Pending |
| Relevance check before LLM generation | Avoids hallucination from poor retrieval, triggers web fallback | — Pending |
| Containerized deployment | Portable across Windows/Xavier/VPS without environment issues | — Pending |

---
*Last updated: 2026-03-06 after initialization*
