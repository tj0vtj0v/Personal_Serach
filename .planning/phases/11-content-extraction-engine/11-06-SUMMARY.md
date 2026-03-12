---
plan: 11-06
phase: 11-content-extraction-engine
status: complete
completed: 2026-03-12
commits:
  - 7640c98
  - 87a4b91
---

# Plan 11-06: ChunkingService — Summary

## What Was Built

Implemented file-type-aware ChunkingService (EXTR-05) using TDD — prose by 512-token recursive split, code by language-aware separators.

## Key Files Created

- `backend/app/extraction/chunking.py` — ChunkingService, chunk_prose(), chunk_code() with LANGUAGE_MAP
- `backend/tests/extraction/test_chunking.py` — 4 passing tests (stubs replaced)

## Implementation Decisions

- Token counting uses tiktoken `cl100k_base` (same encoder as nomic-embed model family)
- Prose splitter: `RecursiveCharacterTextSplitter(chunk_size=512, chunk_overlap=50, length_function=_token_len)`
- Code splitter: `RecursiveCharacterTextSplitter.from_language(language=lang, ...)` with language from LANGUAGE_MAP
- Unknown extensions default to `Language.PYTHON` (safe fallback)
- `chunk_code()` sets `metadata["language"]` to the Language enum value (e.g., "python", "js")
- `ChunkingService.chunk()` routes by extension: known code extensions → chunk_code, everything else → chunk_prose

## Verification

- `pytest tests/extraction/test_chunking.py -x -q` → 4 passed
- Full suite: 95 passed, 0 failures

## Self-Check: PASSED
