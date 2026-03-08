from typing import Protocol, runtime_checkable


@runtime_checkable
class EmbeddingProvider(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts. Returns one float vector per input."""
        ...

    @property
    def model_name(self) -> str:
        """Identifier string for the embedding model in use."""
        ...


@runtime_checkable
class LLMProvider(Protocol):
    def generate(self, prompt: str) -> str:
        """Generate a text completion for the given prompt."""
        ...


@runtime_checkable
class VectorDBProvider(Protocol):
    def upsert(self, collection: str, ids: list[str], vectors: list[list[float]], payloads: list[dict]) -> None:
        """Insert or update vectors with associated payloads."""
        ...

    def search(self, collection: str, query_vector: list[float], limit: int) -> list[dict]:
        """Return top-limit nearest neighbours with their payloads."""
        ...

    def ensure_collection(self, collection: str, vector_size: int) -> None:
        """Create collection if it does not already exist."""
        ...
