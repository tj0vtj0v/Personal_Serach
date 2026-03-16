"""FaceQueryService — name search and embedding search for face pipeline (FACE-03, QURY-07, QURY-08)."""
import logging
from dataclasses import dataclass

from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchAny
from sqlalchemy.orm import Session

from app.db.models import FaceDetection, Person

logger = logging.getLogger(__name__)
FACE_COLLECTION = "face_embeddings"


@dataclass
class FaceSearchResult:
    file_path: str
    person_name: str | None
    bbox: str          # JSON [x1, y1, x2, y2]
    det_score: float
    score: float       # 1.0 for name search (exact); Qdrant score for embedding search
    thumbnail_url: str  # /api/image/serve?path=...


class FaceQueryService:
    def __init__(self, qdrant_client: QdrantClient) -> None:
        self._client = qdrant_client

    def search_by_name(self, name: str, session: Session) -> list[FaceSearchResult]:
        """SQL lookup: persons.name ilike %name% -> face_detections -> files. No vector search."""
        persons = session.query(Person).filter(Person.name.ilike(f"%{name}%")).all()
        results = []
        for person in persons:
            for det in person.detections:
                file_path = det.file.path if det.file else ""
                results.append(FaceSearchResult(
                    file_path=file_path,
                    person_name=person.name,
                    bbox=det.bbox,
                    det_score=det.det_score,
                    score=1.0,
                    thumbnail_url=f"/api/image/serve?path={file_path}",
                ))
        return results

    def search_by_embedding(
        self, embedding: list[float], allowed_source_ids: list[int], limit: int = 20
    ) -> list[FaceSearchResult]:
        """ANN search in face_embeddings Qdrant collection with source-scoped filter."""
        query_filter = None
        if allowed_source_ids:
            query_filter = Filter(must=[
                FieldCondition(key="source_id", match=MatchAny(any=allowed_source_ids))
            ])
        hits = self._client.query_points(
            collection_name=FACE_COLLECTION,
            query=embedding,
            limit=limit,
            query_filter=query_filter,
            with_payload=True,
        )
        results = []
        for h in hits.points:
            p = h.payload or {}
            file_path = p.get("file_path", "")
            results.append(FaceSearchResult(
                file_path=file_path,
                person_name=None,
                bbox=p.get("bbox", "[]"),
                det_score=0.0,
                score=h.score,
                thumbnail_url=f"/api/image/serve?path={file_path}",
            ))
        return results
