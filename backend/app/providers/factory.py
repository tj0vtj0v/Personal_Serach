import os
from app.providers.base import EmbeddingProvider, LLMProvider, VectorDBProvider


def get_embedding_provider() -> EmbeddingProvider:
    provider = os.getenv("EMBEDDING_PROVIDER", "sentence_transformers")
    if provider == "sentence_transformers":
        from app.providers.embedding.sentence_transformers import SentenceTransformersEmbeddingProvider
        model = os.getenv("EMBEDDING_MODEL", "nomic-ai/nomic-embed-text-v1.5")
        return SentenceTransformersEmbeddingProvider(model_name=model)
    if provider == "mock":
        from app.providers.embedding.mock import MockEmbeddingProvider
        return MockEmbeddingProvider()
    raise ValueError(f"Unknown EMBEDDING_PROVIDER: {provider!r}")


def get_llm_provider() -> LLMProvider:
    provider = os.getenv("LLM_PROVIDER", "ollama")
    if provider == "ollama":
        from app.providers.llm.ollama import OllamaLLMProvider
        return OllamaLLMProvider(
            host=os.getenv("OLLAMA_HOST", "http://localhost:11434"),
            model=os.getenv("OLLAMA_MODEL", "llama3.2"),
        )
    if provider == "mock":
        from app.providers.llm.mock import MockLLMProvider
        return MockLLMProvider()
    raise ValueError(f"Unknown LLM_PROVIDER: {provider!r}")


def get_vector_db_provider() -> VectorDBProvider:
    provider = os.getenv("VECTOR_DB_PROVIDER", "qdrant")
    if provider == "qdrant":
        from app.providers.vector_db.qdrant import QdrantVectorDBProvider
        return QdrantVectorDBProvider(
            host=os.getenv("QDRANT_HOST", "localhost"),
            port=int(os.getenv("QDRANT_PORT", "6333")),
        )
    if provider == "memory":
        from app.providers.vector_db.qdrant_memory import QdrantMemoryVectorDBProvider
        return QdrantMemoryVectorDBProvider()
    raise ValueError(f"Unknown VECTOR_DB_PROVIDER: {provider!r}")
