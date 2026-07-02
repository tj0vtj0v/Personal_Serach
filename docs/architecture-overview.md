# Architecture Overview

## Purpose

This document explains the implemented architecture of the Pareto4Proc2 prototype.
The first part describes the general idea. The later sections document the technical structure that is currently present in the repository.

## Problem Statement

Pareto Kanzlei GmbH has internal process handbooks in PDF and Word format. Employees need a faster way to find relevant procedural information without manually scanning large documents.

In practice, the goal is not to replace the handbooks. The goal is to make the information inside them easier to find and easier to verify.

## Prototype Objective

Build a local-first question-answering prototype that:

- accepts natural-language questions
- retrieves relevant passages from internal handbooks
- generates answers grounded in those passages
- shows source references
- can be set up on a new device by following the repository documentation

## Constraints

- documents may contain sensitive internal information
- deployment should work locally without relying on external cloud services
- the system is a prototype, not a full production platform
- architecture should remain simple enough for a student team to build and explain

## High-Level Requirements

- support PDF and DOCX input
- preserve document metadata such as file path, page, section, or title where possible
- support semantic search with filename-aware boosting
- produce answers with explicit source grounding
- allow re-indexing when documents change

## Non-Goals

- full enterprise access control
- multi-user production hosting
- advanced workflow automation around document updates
- perfect legal certainty of generated answers
- server-side API-key validation for the current prototype

## End-to-End Flow

General flow:

```text
Handbooks
  -> prepare content for search
  -> store searchable text sections

User question
  -> search matching sections
  -> generate answer from those sections
  -> show answer with sources
```

Technical flow:

```text
Documents
  -> src/ingestion/run_pipeline.py
  -> Normalized text + metadata
  -> Semantic chunking with token-size guard
  -> Embeddings (all-MiniLM-L6-v2)
  -> PostgreSQL + pgvector

User question
  -> LibreChat custom endpoint
  -> pareto-api /v1/chat/completions
  -> Semantic retrieval with filename boost
  -> Relevance filtering and local cross-encoder reranking
  -> Context assembly
  -> Ollama generation model
  -> Response with citations
```

## Architectural Principles

### 1. Keep retrieval and generation separate

The system should first find evidence, then generate an answer from that evidence. This makes the prototype easier to test and improve.

### 2. Store rich metadata with every chunk

Each stored chunk should keep enough metadata to trace the source and optionally recover nearby context later.

Currently stored metadata includes:

- file path
- file name
- file type
- page number and total pages for PDFs
- section name and section index for DOCX files
- last modified timestamp

### 3. Prefer chunk-based retrieval over whole-file retrieval

Whole-file retrieval usually adds too much irrelevant context. Chunk-based retrieval is the default approach. Whole-file or neighbor expansion can still be used as an optional enhancement.

### 4. Combine semantic retrieval with filename hints and reranking

Some user questions contain a known file name. The retriever uses pgvector cosine search as the initial ranking step and adds a small boost when the query contains the exact file name or file path. It then removes chunks below `retrieval.min_relevance_score` and reranks the remaining top candidates with a local cross-encoder (`jinaai/jina-reranker-v2-base-multilingual` by default). Generation no longer performs score filtering; it receives the already filtered and reranked chunks and inserts them into the prompt context.

### 5. Keep the user interface simple

The prototype should focus on proving the retrieval and answering workflow, not on advanced frontend complexity.

## Main Components

### Ingestion

Prepares the source documents for the system.
It reads PDF and DOCX files, extracts the text, cleans formatting artifacts, and keeps source metadata.

### Indexing

Turns the prepared text into searchable sections.
It splits documents into chunks, creates embeddings, and stores them in a local vector database. The chunker first uses sentence-level semantic similarity and then recursively splits oversized chunks at the weakest semantic boundary until the configured token budget is satisfied.

### Retrieval

Finds the text sections that are most likely to answer a user question.
It uses pgvector for database-side cosine search, applies filename/path boosts, filters weak matches, and optionally reranks the surviving candidates with a local cross-encoder loaded during API startup.

### Generation

Creates the final answer from the retrieved text sections.
The local LLM should answer only from the provided context and include source references.

### UI

LibreChat provides the local chat interface. It calls the Pareto backend through the custom endpoint defined in `librechat.yaml`.

### Evaluation

Checks whether the system retrieves relevant evidence and produces useful answers on representative test questions.

## Implemented Technology Choices

- Python for the custom backend
- LibreChat as the frontend
- PostgreSQL 15 with pgvector as vector database
- `all-MiniLM-L6-v2` as local embedding model
- `jinaai/jina-reranker-v2-base-multilingual` as local cross-encoder reranker
- Ollama with `${PARETO_LLM_MODEL:-gemma4:e2b}` for answer generation
- `gemma4:12b` for LLM-as-a-Judge evaluation
- Docker Compose for local orchestration

## Current Limitations

- no true token-by-token model streaming; SSE responses are framed after generation
- no server-side validation of the configured LibreChat API key
- no role-based filtering of source documents
- no full hybrid lexical/vector search
- no incremental skip of unchanged files; current runs replace chunks for each discovered file
- PDF text extraction does not process images or scanned pages without text

## Success Criteria

The prototype is successful if it can:

- ingest a representative set of handbooks
- answer example questions with traceable source references
- run locally with documented setup steps
- be understood, extended, and demonstrated by the whole team
