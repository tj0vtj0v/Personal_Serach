"""ImageQueryService — text-to-image and image-to-image CLIP search (QURY-05, QURY-06).

CRITICAL: Uses TextEmbedding("Qdrant/clip-ViT-B-32-text") for text queries — this is a
DIFFERENT model from the 768-dim nomic-embed used by QueryService. Both CLIP encoders
produce 512-dim vectors in the same embedding space as the image_clips collection.
DO NOT substitute with the existing EmbeddingProvider from providers/factory.py.
"""
import logging
from dataclasses import dataclass

from fastembed import ImageEmbedding, TextEmbedding
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchAny

logger = logging.getLogger(__name__)

IMAGE_COLLECTION = "image_clips"
CLIP_TEXT_MODEL = "Qdrant/clip-ViT-B-32-text"
CLIP_IMAGE_MODEL = "Qdrant/clip-ViT-B-32-vision"


@dataclass
class ImageSearchResult:
    file_path: str
    mime_type: str
    frame_index: int
    frame_time_sec: float | None
    score: float
    source_id: int


class ImageQueryService:
    """Searches the image_clips Qdrant collection using CLIP vectors."""

    def __init__(self, qdrant_client: QdrantClient) -> None:
        self._client = qdrant_client
        # Module-level singletons — ONNX model loads once, ~340 MB each.
        # Tests must mock these to avoid network/disk access.
        self._text_model = TextEmbedding(model_name=CLIP_TEXT_MODEL)
        self._image_model = ImageEmbedding(model_name=CLIP_IMAGE_MODEL)

    def _build_filter(self, allowed_source_ids: list[int]) -> Filter | None:
        if not allowed_source_ids:
            return None
        return Filter(must=[
            FieldCondition(key="source_id", match=MatchAny(any=allowed_source_ids))
        ])

    def _hits_to_results(self, hits) -> list[ImageSearchResult]:
        results = []
        for h in hits.points:
            p = h.payload or {}
            results.append(ImageSearchResult(
                file_path=p.get("file_path", ""),
                mime_type=p.get("mime_type", ""),
                frame_index=p.get("frame_index", 0),
                frame_time_sec=p.get("frame_time_sec"),
                score=h.score,
                source_id=p.get("source_id", 0),
            ))
        return results

    def search_by_text(
        self, query: str, allowed_source_ids: list[int], limit: int = 20
    ) -> list[ImageSearchResult]:
        """Encode text query with CLIP text encoder, search image_clips (QURY-05)."""
        text_vec = list(self._text_model.embed([query]))[0].tolist()
        hits = self._client.query_points(
            collection_name=IMAGE_COLLECTION,
            query=text_vec,
            using="clip",
            limit=limit,
            query_filter=self._build_filter(allowed_source_ids),
            with_payload=True,
        )
        return self._hits_to_results(hits)

    def search_by_image(
        self, image_path: str, allowed_source_ids: list[int], limit: int = 20
    ) -> list[ImageSearchResult]:
        """Encode image file with CLIP image encoder, search image_clips (QURY-06)."""
        image_vec = list(self._image_model.embed([image_path]))[0].tolist()
        hits = self._client.query_points(
            collection_name=IMAGE_COLLECTION,
            query=image_vec,
            using="clip",
            limit=limit,
            query_filter=self._build_filter(allowed_source_ids),
            with_payload=True,
        )
        return self._hits_to_results(hits)
