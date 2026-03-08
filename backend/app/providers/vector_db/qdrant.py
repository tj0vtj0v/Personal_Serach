from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
import uuid


class QdrantVectorDBProvider:
    def __init__(self, host: str = "localhost", port: int = 6333):
        self._client = QdrantClient(host=host, port=port)

    def ensure_collection(self, collection: str, vector_size: int) -> None:
        if not self._client.collection_exists(collection):
            self._client.create_collection(
                collection_name=collection,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )

    def upsert(self, collection: str, ids: list[str], vectors: list[list[float]], payloads: list[dict]) -> None:
        points = [
            PointStruct(id=str(uuid.uuid4()), vector=v, payload=p)
            for v, p in zip(vectors, payloads)
        ]
        self._client.upsert(collection_name=collection, points=points)

    def search(self, collection: str, query_vector: list[float], limit: int) -> list[dict]:
        results = self._client.query_points(
            collection_name=collection,
            query=query_vector,
            limit=limit,
        )
        return [{"score": r.score, "payload": r.payload} for r in results.points]
