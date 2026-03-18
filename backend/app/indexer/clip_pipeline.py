"""CLIPPipeline — CLIP image embeddings into image_clips Qdrant collection (EXTR-06).

Handles three image sources:
  1. Standalone image files on disk (upsert_image)
  2. In-memory images extracted from PDFs/Office docs (upsert_extracted_image)
  3. Video keyframes produced by VideoKeyframeExtractor (upsert_video_keyframes)

Point ID scheme (uuid5, same as EmbedPipeline — idempotent upsert):
  Standalone image:  uuid5(NAMESPACE_URL, f"{file_id}:img:{frame_index}")
  Extracted image:   uuid5(NAMESPACE_URL, f"{file_id}:ext:{source_page}:{source_shape}")
  Video keyframe:    uuid5(NAMESPACE_URL, f"{file_id}:vid:{frame_index}")
"""
import os
import tempfile
import uuid
import logging
from pathlib import Path

from fastembed import ImageEmbedding
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

from app.extraction.base import ImageItem
from app.indexer.video import VideoKeyframeExtractor

logger = logging.getLogger(__name__)

IMAGE_COLLECTION = "image_clips"
CLIP_DIM = 512  # Qdrant/clip-ViT-B-32-vision output dimension


class CLIPPipeline:
    """Generates CLIP embeddings and upserts image/video points to image_clips."""

    def __init__(self, qdrant_client: QdrantClient) -> None:
        self._client = qdrant_client
        # Loaded once — downloading ~340 MB ONNX weights on first instantiation.
        # Tests must mock ImageEmbedding to avoid network dependency.
        self._model = ImageEmbedding(model_name="Qdrant/clip-ViT-B-32-vision")
        self._video_extractor = VideoKeyframeExtractor()
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        """Create the image_clips collection if it does not exist."""
        if not self._client.collection_exists(IMAGE_COLLECTION):
            self._client.create_collection(
                collection_name=IMAGE_COLLECTION,
                vectors_config={"clip": VectorParams(size=CLIP_DIM, distance=Distance.COSINE)},
            )
            logger.info("Created Qdrant collection '%s' (dim=%d)", IMAGE_COLLECTION, CLIP_DIM)

    def _embed_path(self, path: str) -> list[float]:
        """Embed an image file at path. fastembed accepts path strings only."""
        return list(self._model.embed([path]))[0].tolist()

    def _embed_bytes(self, data: bytes, ext: str) -> list[float]:
        """Embed in-memory image bytes via a temp file. Cleans up on completion."""
        with tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False) as tmp:
            tmp.write(data)
            tmp_path = tmp.name
        try:
            return self._embed_path(tmp_path)
        finally:
            os.unlink(tmp_path)

    def _upsert_point(self, point_id: str, vec: list[float], payload: dict) -> str:
        self._client.upsert(
            collection_name=IMAGE_COLLECTION,
            points=[PointStruct(id=point_id, vector={"clip": vec}, payload=payload)],
        )
        return point_id

    def upsert_image(
        self,
        file_id: int,
        source_id: int,
        file_path: str,
        mime_type: str,
        frame_index: int = 0,
        frame_time_sec: float | None = None,
    ) -> str:
        """Embed a standalone image file and upsert to image_clips. Returns point_id."""
        point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{file_id}:img:{frame_index}"))
        vec = self._embed_path(file_path)
        return self._upsert_point(point_id, vec, {
            "file_id": file_id,
            "source_id": source_id,
            "file_path": file_path,
            "mime_type": mime_type,
            "frame_index": frame_index,
            "frame_time_sec": frame_time_sec,
        })

    def upsert_extracted_image(
        self,
        file_id: int,
        source_id: int,
        parent_file_path: str,
        img_item: ImageItem,
    ) -> str:
        """Embed an in-memory image extracted from a PDF/Office doc and upsert. Returns point_id."""
        page = img_item.source_page or 0
        shape = img_item.source_shape or "unknown"
        point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{file_id}:ext:{page}:{shape}"))
        vec = self._embed_bytes(img_item.data, img_item.ext)
        return self._upsert_point(point_id, vec, {
            "file_id": file_id,
            "source_id": source_id,
            "file_path": parent_file_path,
            "mime_type": f"image/{img_item.ext}",
            "frame_index": 0,
            "frame_time_sec": None,
        })

    def upsert_video_keyframes(
        self,
        file_id: int,
        source_id: int,
        file_path: str,
        mime_type: str,
    ) -> tuple[list[str], list[str]]:
        """Extract keyframes from a video and upsert each as a CLIP point.

        Returns tuple of (point_ids, keyframe_temp_paths). Caller is responsible for
        unlinking keyframe_temp_paths after use (e.g. after face detection).
        """
        frames = self._video_extractor.extract_keyframes(file_path)
        if not frames:
            logger.info("No keyframes extracted from %s (too long or unreadable)", file_path)
            return ([], [])

        point_ids: list[str] = []
        keyframe_paths: list[str] = []
        for frame_index, (pil_image, ts) in enumerate(frames):
            point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{file_id}:vid:{frame_index}"))
            # Save PIL frame to temp file — fastembed requires file path input
            with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
                pil_image.save(tmp.name, format="JPEG")
                tmp_path = tmp.name
            vec = self._embed_path(tmp_path)
            # NOTE: tmp_path is NOT unlinked here — caller must unlink after face processing
            keyframe_paths.append(tmp_path)
            self._upsert_point(point_id, vec, {
                "file_id": file_id,
                "source_id": source_id,
                "file_path": file_path,
                "mime_type": mime_type,
                "frame_index": frame_index,
                "frame_time_sec": ts,
            })
            point_ids.append(point_id)
        return (point_ids, keyframe_paths)
