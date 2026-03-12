"""LLM context assembly tests — QURY-03."""
import pytest


def test_context_assembly_uses_full_file_when_under_token_limit():
    """assemble_context() returns full file text when token count <= MAX_CONTEXT_TOKENS (8000).
    Uses tiktoken cl100k_base encoding for counting."""
    from app.query.context import assemble_context, MAX_CONTEXT_TOKENS

    # Short text well under the 8000 token limit
    short_text = "Hello world. This is a short document."
    chunk_meta = {"page": 0}

    result = assemble_context(short_text, chunk_meta)
    assert result == short_text


def test_context_assembly_windows_large_file():
    """assemble_context() returns ±5 pages around matched chunk + first/last 5 pages
    when token count > MAX_CONTEXT_TOKENS. Never returns more than MAX_CONTEXT_TOKENS tokens."""
    import tiktoken
    from app.query.context import assemble_context, MAX_CONTEXT_TOKENS

    enc = tiktoken.get_encoding("cl100k_base")

    # Create a large text with 20 distinct pages
    # Each page has ~600 tokens to ensure total exceeds 8000
    page_texts = []
    for i in range(20):
        # Create page text with ~600 tokens (each word ~1 token, ~600 words)
        page_text = f"Page {i} content. " + ("word " * 590)
        page_texts.append(page_text)

    full_text = "\n---\n".join(page_texts)

    # Verify it's actually over the limit
    total_tokens = len(enc.encode(full_text))
    assert total_tokens > MAX_CONTEXT_TOKENS, f"Test data too small: {total_tokens} tokens"

    # Query hits page 10 (middle)
    chunk_meta = {"page": 10}
    result = assemble_context(full_text, chunk_meta)

    result_tokens = len(enc.encode(result))
    assert result_tokens <= MAX_CONTEXT_TOKENS, (
        f"Result exceeds MAX_CONTEXT_TOKENS: {result_tokens} > {MAX_CONTEXT_TOKENS}"
    )

    # Result should include content from page 10 (matched page)
    assert "Page 10" in result

    # Result should not be empty
    assert len(result) > 0
