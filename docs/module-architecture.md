# Module Architecture

## Purpose

This document defines the module split for the prototype and the responsibility boundary of each module.
It focuses on the concept of each module, not on class-level or library-level implementation details.

## Repository-Level Structure

```text
src/
|-- api/
|-- common/
|-- database/
|-- evaluation/
|-- generation/
|-- indexing/
|-- ingestion/
`-- retrieval/
```

## Key Statements

- Keep modules small and clearly separated.
- Retrieval and generation remain independent.
- Each module should expose only the minimum interface needed by the next one.
- Shared code belongs in `common`, not spread across feature folders.
- Module owners may optimize internally, but should not break agreed interfaces without alignment.

## Module Responsibilities

### `src/common`

Shared concepts and helper structures used across multiple modules.
This avoids redefining the same data shape or configuration idea in several places.

### `src/ingestion`

Turns source documents into clean text with source information.
The module should preserve enough metadata to trace later answers back to the original file and location.

### `src/indexing`

Prepares the extracted text for search.
It splits documents into useful sections, represents their meaning for semantic search, and stores them together with metadata. The current splitter first groups sentences by semantic similarity and then recursively splits oversized chunks at the weakest adjacent-sentence similarity until the token-size limit is satisfied.

### `src/retrieval`

Finds the most relevant stored sections for a user question.
The current implementation uses pgvector cosine search over stored embeddings, boosts chunks when the query contains the source file name or file path, filters chunks below the configured retrieval relevance threshold, and reranks the remaining candidates with a local cross-encoder when reranking is enabled.

### `src/generation`

Creates a readable answer from the retrieved evidence.
The answer should stay grounded in the provided context and include source references. Generation does not perform relevance filtering; it formats the chunks provided by retrieval into the prompt context.

### `src/api`

Exposes the OpenAI-compatible HTTP endpoint used by LibreChat.
It accepts `POST /v1/chat/completions`, extracts the latest user message, runs retrieval and generation, and returns a LibreChat-compatible response.

### `src/database`

Contains database session handling, ORM models, repository logic, and helper functions for reading and replacing stored chunks in PostgreSQL with pgvector.

### `src/evaluation`

Supports test questions and quality checks.
It helps evaluate whether the system finds the right evidence and produces useful answers.

## Frontend Boundary

There is no custom `src/ui` module in this repository. The user interface is provided by the `LibreChat/` submodule and configured through `librechat.yaml`.
