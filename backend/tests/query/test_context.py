"""LLM context assembly stubs — QURY-03."""
import pytest


@pytest.mark.skip(reason="Wave 0 stub — implement in plan 13-02 (QURY-03)")
def test_context_assembly_uses_full_file_when_under_token_limit():
    """assemble_context() returns full file text when token count <= MAX_CONTEXT_TOKENS (8000).
    Uses tiktoken cl100k_base encoding for counting."""
    ...


@pytest.mark.skip(reason="Wave 0 stub — implement in plan 13-02 (QURY-03)")
def test_context_assembly_windows_large_file():
    """assemble_context() returns ±5 pages around matched chunk + first/last 5 pages
    when token count > MAX_CONTEXT_TOKENS. Never returns more than MAX_CONTEXT_TOKENS tokens."""
    ...
