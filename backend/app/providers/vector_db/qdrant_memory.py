from qdrant_client import QdrantClient
from app.providers.vector_db.qdrant import QdrantVectorDBProvider


class QdrantMemoryVectorDBProvider(QdrantVectorDBProvider):
    """In-process Qdrant using ':memory:' — no Docker/network needed for tests."""

    def __init__(self):
        # Do NOT call super().__init__() — that would attempt a network connection
        self._client = QdrantClient(":memory:")
