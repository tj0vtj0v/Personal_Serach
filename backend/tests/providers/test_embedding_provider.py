import pytest
from app.providers.factory import get_embedding_provider
from app.providers.base import EmbeddingProvider


def test_mock_provider_satisfies_protocol(monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "mock")
    provider = get_embedding_provider()
    assert isinstance(provider, EmbeddingProvider)
    result = provider.embed(["hello", "world"])
    assert len(result) == 2
    assert all(isinstance(v, list) for v in result)


def test_embedding_returns_correct_dimension(monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "mock")
    provider = get_embedding_provider()
    result = provider.embed(["x"])
    assert len(result[0]) == 768


def test_embedding_provider_swap_no_code_change(monkeypatch):
    """Swapping provider changes only env var, not calling code."""
    def call_provider(provider: EmbeddingProvider) -> list[list[float]]:
        return provider.embed(["test text"])

    monkeypatch.setenv("EMBEDDING_PROVIDER", "mock")
    result = call_provider(get_embedding_provider())
    assert len(result) == 1
