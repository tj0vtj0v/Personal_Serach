class MockEmbeddingProvider:
    """Returns deterministic 768-dim zero-vectors. No model download needed."""

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[0.0] * 768 for _ in texts]

    @property
    def model_name(self) -> str:
        return "mock-embedding-model"
