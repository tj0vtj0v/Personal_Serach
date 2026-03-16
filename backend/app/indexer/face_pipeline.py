"""FacePipeline — InsightFace face detection + ArcFace embedding upsert (EXTR-08).

Mirrors CLIPPipeline pattern from Phase 14:
  - process_image() is the public API, called from IndexerService after CLIP stage
  - ANN-based person assignment preserves FACE-04 stability across re-index runs

HARDWARE NOTE:
  - RTX 4070 Ti: providers=['CUDAExecutionProvider', 'CPUExecutionProvider']
  - Jetson Xavier / CPU_ONLY: providers=['CPUExecutionProvider'], name='buffalo_sc', ctx_id=-1
  - Controlled via HARDWARE_PROFILE env var (set by hardware detection in lifespan)
"""
import json
import logging
import os
import uuid

import cv2
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from sqlalchemy.orm import Session

from app.db.models import FaceDetection, Person

logger = logging.getLogger(__name__)

FACE_COLLECTION = "face_embeddings"
FACE_DIM = 512
FACE_DET_THRESHOLD = float(os.getenv("FACE_DET_THRESHOLD", "0.5"))
FACE_MATCH_THRESHOLD = float(os.getenv("FACE_MATCH_THRESHOLD", "0.45"))


def _build_providers() -> tuple[list[str], str, int]:
    """Return (onnx_providers, model_name, ctx_id) based on hardware profile."""
    profile = os.getenv("HARDWARE_PROFILE", "HIGH_END_GPU")
    if profile in ("CPU_ONLY", "JETSON"):
        return ["CPUExecutionProvider"], "buffalo_sc", -1
    return ["CUDAExecutionProvider", "CPUExecutionProvider"], "buffalo_l", 0


class FacePipeline:
    """Detects faces in images and upserts ArcFace embeddings to Qdrant face_embeddings."""

    def __init__(self, qdrant_client: QdrantClient, session: Session) -> None:
        self._client = qdrant_client
        self._session = session
        providers, model_name, ctx_id = _build_providers()
        # Import inside __init__ so tests can mock insightface.app.FaceAnalysis
        import insightface
        self._app = insightface.app.FaceAnalysis(name=model_name, providers=providers)
        self._app.prepare(ctx_id=ctx_id, det_size=(640, 640))
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        if not self._client.collection_exists(FACE_COLLECTION):
            self._client.create_collection(
                collection_name=FACE_COLLECTION,
                vectors_config=VectorParams(size=FACE_DIM, distance=Distance.COSINE),
            )
            logger.info("Created Qdrant collection '%s' (dim=%d)", FACE_COLLECTION, FACE_DIM)

    def process_image(self, file_id: int, source_id: int, file_path: str) -> list[str]:
        """Detect all faces, upsert embeddings, record in SQLite. Returns list of Qdrant point_ids."""
        img = cv2.imread(file_path)
        if img is None:
            return []

        faces = self._app.get(img)
        point_ids = []
        for i, face in enumerate(faces):
            if face.det_score < FACE_DET_THRESHOLD:
                continue
            emb = face.normed_embedding.tolist()
            bbox = json.dumps(face.bbox.tolist())
            point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{file_id}:face:{i}"))

            self._client.upsert(
                collection_name=FACE_COLLECTION,
                points=[PointStruct(
                    id=point_id,
                    vector=emb,
                    payload={
                        "file_id": file_id,
                        "source_id": source_id,
                        "file_path": file_path,
                        "face_index": i,
                        "bbox": bbox,
                    },
                )],
            )

            person_id = self._assign_person(emb, point_id)
            det = FaceDetection(
                file_id=file_id,
                vector_id=point_id,
                person_id=person_id,
                bbox=bbox,
                det_score=float(face.det_score),
                confirmed=0,
            )
            self._session.add(det)
            point_ids.append(point_id)

        return point_ids

    def _assign_person(self, embedding: list[float], exclude_point_id: str) -> int | None:
        """Query face_embeddings for nearest neighbor; assign existing person_id if score >= threshold."""
        try:
            hits = self._client.query_points(
                collection_name=FACE_COLLECTION,
                query=embedding,
                limit=2,
                with_payload=True,
            )
        except Exception:
            return None

        for hit in hits.points:
            if str(hit.id) == exclude_point_id:
                continue
            if hit.score >= FACE_MATCH_THRESHOLD:
                det = self._session.query(FaceDetection).filter_by(
                    vector_id=str(hit.id)
                ).first()
                if det and det.person_id is not None:
                    return det.person_id
            break
        return None
