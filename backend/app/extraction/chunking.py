"""
ChunkingService — file-type-aware chunking.

Prose files (.txt, .md, .docx, etc.) use 512-token recursive split with 50-token overlap.
Code files (.py, .js, .ts, etc.) use language-aware separators at function/class boundaries.
Token counting uses tiktoken cl100k_base (same encoder as nomic-embed).
"""
import tiktoken
from langchain_text_splitters import RecursiveCharacterTextSplitter, Language
from pathlib import Path

from app.extraction.base import ExtractedChunk

_enc = tiktoken.get_encoding("cl100k_base")

PROSE_CHUNK_TOKENS = 512
PROSE_CHUNK_OVERLAP = 50

LANGUAGE_MAP: dict[str, Language] = {
    ".py": Language.PYTHON,
    ".js": Language.JS,
    ".ts": Language.TS,
    ".java": Language.JAVA,
    ".go": Language.GO,
    ".rs": Language.RUST,
    ".c": Language.C,
    ".cpp": Language.CPP,
    ".cs": Language.CSHARP,
}

CODE_EXTENSIONS = set(LANGUAGE_MAP.keys())
PROSE_EXTENSIONS = {".txt", ".md", ".docx"}


def _token_len(text: str) -> int:
    return len(_enc.encode(text))


def chunk_prose(text: str, chunk_index_offset: int = 0) -> list[ExtractedChunk]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=PROSE_CHUNK_TOKENS,
        chunk_overlap=PROSE_CHUNK_OVERLAP,
        length_function=_token_len,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    parts = splitter.split_text(text)
    return [
        ExtractedChunk(text=p, chunk_index=chunk_index_offset + i, metadata={})
        for i, p in enumerate(parts)
    ]


def chunk_code(text: str, suffix: str, chunk_index_offset: int = 0) -> list[ExtractedChunk]:
    lang = LANGUAGE_MAP.get(suffix.lower(), Language.PYTHON)
    splitter = RecursiveCharacterTextSplitter.from_language(
        language=lang,
        chunk_size=PROSE_CHUNK_TOKENS,
        chunk_overlap=PROSE_CHUNK_OVERLAP,
    )
    parts = splitter.split_text(text)
    return [
        ExtractedChunk(text=p, chunk_index=chunk_index_offset + i, metadata={"language": lang.value})
        for i, p in enumerate(parts)
    ]


class ChunkingService:
    def chunk(self, text: str, file_suffix: str, chunk_index_offset: int = 0) -> list[ExtractedChunk]:
        if file_suffix.lower() in CODE_EXTENSIONS:
            return chunk_code(text, file_suffix, chunk_index_offset)
        return chunk_prose(text, chunk_index_offset)
