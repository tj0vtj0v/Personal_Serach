from common.datatypes import (
    DBChunk,
    DocumentData,
    EmbeddingVector,
    EvaluationResult,
    GeneratedAnswer,
)

__all__ = [
    "DBChunk",
    "DocumentData",
    "EmbeddingService",
    "EmbeddingVector",
    "EvaluationResult",
    "GeneratedAnswer",
]


def __getattr__(name: str):
    if name == "EmbeddingService":
        from common.embedding_service import EmbeddingService

        return EmbeddingService
    raise AttributeError(f"module 'common' has no attribute {name!r}")
