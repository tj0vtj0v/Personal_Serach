"""LLM context assembly — QURY-03.

assemble_context(full_text, chunk_meta) -> str:
  - If tiktoken token count <= MAX_CONTEXT_TOKENS (8000): return full_text
  - Else: return ±5 pages around chunk_meta["page"] + first/last 5 pages (no duplicates),
    joined by "\\n---\\n", trimmed to stay under MAX_CONTEXT_TOKENS.
"""
from __future__ import annotations

import tiktoken

MAX_CONTEXT_TOKENS: int = 8000

# Page separator used both when reading pages from full_text and when joining output
_PAGE_SEP = "\n---\n"

_ENC = tiktoken.get_encoding("cl100k_base")


def assemble_context(full_text: str, chunk_meta: dict) -> str:
    """Assemble LLM context from file text.

    Args:
        full_text: Complete extracted text of the file (pages joined by "\\n---\\n").
        chunk_meta: Qdrant payload chunk_metadata dict — must contain "page" (int, 0-based).

    Returns:
        String to pass to the LLM. Either the full file or a windowed selection.
    """
    tokens = _ENC.encode(full_text)
    if len(tokens) <= MAX_CONTEXT_TOKENS:
        return full_text

    # Split into pages by the standard separator
    pages = full_text.split(_PAGE_SEP)
    n_pages = len(pages)

    matched_page = int(chunk_meta.get("page", 0))

    # Collect page indices: first/last 5 + ±5 around matched page
    window_start = max(0, matched_page - 5)
    window_end = min(n_pages - 1, matched_page + 5)

    selected_indices: list[int] = []

    # First 5 pages
    for i in range(min(5, n_pages)):
        if i not in selected_indices:
            selected_indices.append(i)

    # ±5 pages around matched chunk
    for i in range(window_start, window_end + 1):
        if i not in selected_indices:
            selected_indices.append(i)

    # Last 5 pages
    last_start = max(0, n_pages - 5)
    for i in range(last_start, n_pages):
        if i not in selected_indices:
            selected_indices.append(i)

    selected_indices.sort()

    # Build output respecting MAX_CONTEXT_TOKENS
    selected_pages = [pages[i] for i in selected_indices]
    result = _PAGE_SEP.join(selected_pages)

    # Final token check — trim trailing pages if still over limit
    result_tokens = _ENC.encode(result)
    if len(result_tokens) <= MAX_CONTEXT_TOKENS:
        return result

    # Trim: drop pages from end until under limit (keeps first/window priority)
    while len(selected_pages) > 1:
        selected_pages.pop()
        result = _PAGE_SEP.join(selected_pages)
        if len(_ENC.encode(result)) <= MAX_CONTEXT_TOKENS:
            return result

    # Last resort: truncate the single remaining page to token limit
    single = selected_pages[0]
    enc_single = _ENC.encode(single)
    if len(enc_single) > MAX_CONTEXT_TOKENS:
        single = _ENC.decode(enc_single[:MAX_CONTEXT_TOKENS])
    return single
