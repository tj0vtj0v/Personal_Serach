class MockLLMProvider:
    """Returns a fixed string that includes the prompt. No Ollama connection needed."""

    def generate(self, prompt: str) -> str:
        return f"[mock response to: {prompt[:40]}]"
