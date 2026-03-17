"""EmbedPipeline — dense + BM25 sparse upsert to Qdrant with deterministic point IDs."""
import uuid
import logging
from pathlib import Path

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, VectorParams, SparseVectorParams, Modifier,
    PointStruct, SparseVector, PointIdsList,
)
from fastembed import SparseTextEmbedding

from app.providers.base import EmbeddingProvider

logger = logging.getLogger(__name__)

COLLECTION_NAME = "text_chunks"
DENSE_DIM = 768  # nomic-embed-text-v1.5 default; overridden at construction if needed


class EmbedPipeline:
    """Generates dense + BM25 sparse embeddings and upserts to Qdrant."""

    def __init__(self, qdrant_client: QdrantClient, embedder: EmbeddingProvider) -> None:
        self._client = qdrant_client
        self._embedder = embedder
        self._sparse_model = SparseTextEmbedding(model_name="Qdrant/bm25")
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        """Create the hybrid collection if it does not exist.
        CRITICAL: Modifier.IDF must be set at creation — cannot be added later.
        """
        if not self._client.collection_exists(COLLECTION_NAME):
            # Derive dimension from a test embed to handle non-default embedding models
            test_vec = self._embedder.embed(["test"])[0]
            dim = len(test_vec)
            self._client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config={"dense": VectorParams(size=dim, distance=Distance.COSINE)},
                sparse_vectors_config={
                    "bm25": SparseVectorParams(modifier=Modifier.IDF)
                    # Modifier.IDF is a locked project decision (STATE.md).
                    # Omitting it causes BM25 keyword search to silently degrade.
                },
            )
            logger.info("Created Qdrant collection '%s' (dim=%d, BM25+IDF)", COLLECTION_NAME, dim)

    def upsert_chunk(
        self,
        file_id: int,
        chunk_index: int,
        text: str,
        payload: dict,
    ) -> str:
        """Embed and upsert a single chunk. Returns the deterministic point UUID.

        Payload MUST NOT contain raw text (INDX-02).
        Caller provides payload with: file_id, source_id, file_path, chunk_index, mime_type, chunk_metadata.
        """
        # Deterministic ID: same file+chunk always → same UUID → idempotent upsert
        point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{file_id}:{chunk_index}"))

        # Dense embedding
        dense_vec = self._embedder.embed([text])[0]

        # BM25 sparse embedding (IDF applied server-side by Qdrant)
        sparse_result = list(self._sparse_model.embed([text]))[0]

        assert "text" not in payload, "EmbedPipeline: raw text must not appear in payload (INDX-02)"

        self._client.upsert(
            collection_name=COLLECTION_NAME,
            points=[
                PointStruct(
                    id=point_id,
                    vector={
                        "dense": dense_vec,
                        "bm25": SparseVector(
                            indices=sparse_result.indices.tolist(),
                            values=sparse_result.values.tolist(),
                        ),
                    },
                    payload=payload,
                )
            ],
        )
        return point_id

    def delete_file_vectors(self, vector_ids: list[str]) -> None:
        """Delete Qdrant points by their vector_ids. Idempotent — safe to call with empty list."""
        if not vector_ids:
            return
        self._client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=PointIdsList(points=vector_ids),
        )
