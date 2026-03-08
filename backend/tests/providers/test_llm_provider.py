import pytest
from app.providers.factory import get_llm_provider
from app.providers.base import LLMProvider


def test_mock_llm_satisfies_protocol(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    provider = get_llm_provider()
    assert isinstance(provider, LLMProvider)
    result = provider.generate("hello")
    assert isinstance(result, str)


def test_mock_llm_returns_deterministic_response(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    provider = get_llm_provider()
    result = provider.generate("test prompt")
    assert "test prompt" in result
