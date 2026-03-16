"""Face search and management router — FACE-02, FACE-03, QURY-07, QURY-08.

Endpoints (all mounted at /faces prefix inside the router, included at /api in main.py):
  GET    /faces                              — list all Person clusters
  PATCH  /faces/{person_id}/name             — assign name to person
  GET    /faces/{person_id}/detections       — list face detections for person
  POST   /faces/detections/{id}/confirm      — set confirmed=1
  DELETE /faces/detections/{id}/confirm      — set confirmed=0 (reject)
  GET    /faces/search?name=...             — name-based face search
  POST   /faces/search/upload               — embedding-based face search from image
  POST   /faces/cluster                     — trigger HDBSCAN re-clustering (202)
"""
from __future__ import annotations

import io
import logging
import os
import tempfile
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from PIL import Image
from pydantic import BaseModel
from qdrant_client import QdrantClient
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.permissions import PermissionFilteredQuery
from app.db.base import get_session
from app.db.models import FaceDetection, Person
from app.indexer.cluster_service import ClusteringService
from app.query.face_service import FaceQueryService, FaceSearchResult

logger = logging.getLogger(__name__)

router = APIRouter(tags=["face-search"])

# ---------------------------------------------------------------------------
# Module-level singletons (lazy)
# ---------------------------------------------------------------------------

_face_service: FaceQueryService | None = None
_face_pipeline_app = None  # insightface.app.FaceAnalysis instance


def _make_face_service() -> FaceQueryService:
    qdrant = QdrantClient(
        host=os.getenv("QDRANT_HOST", "localhost"),
        port=int(os.getenv("QDRANT_PORT", "6333")),
    )
    return FaceQueryService(qdrant_client=qdrant)


def _get_face_service() -> FaceQueryService:
    global _face_service
    if _face_service is None:
        _face_service = _make_face_service()
    return _face_service


def _get_face_pipeline():
    """Return a lazy-loaded insightface.app.FaceAnalysis instance for upload search.

    Imported lazily to avoid loading the 326 MB buffalo_l model unless the
    upload-search endpoint is actually called.
    """
    global _face_pipeline_app
    if _face_pipeline_app is None:
        import insightface
        from app.indexer.face_pipeline import _build_providers
        providers, model_name, ctx_id = _build_providers()
        _face_pipeline_app = insightface.app.FaceAnalysis(name=model_name, providers=providers)
        _face_pipeline_app.prepare(ctx_id=ctx_id, det_size=(640, 640))
    return _face_pipeline_app


# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------

class PersonResponse(BaseModel):
    id: int
    name: str | None
    detection_count: int
    cover_thumbnail_url: str | None


class FaceDetectionResponse(BaseModel):
    id: int
    file_path: str
    bbox: str
    det_score: float
    confirmed: bool
    thumbnail_url: str


class FaceSearchResponse(BaseModel):
    file_path: str
    person_name: str | None
    bbox: str
    det_score: float
    score: float
    thumbnail_url: str


class AssignNameRequest(BaseModel):
    name: str


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/faces", dependencies=[Depends(get_current_user)])
def list_persons(
    session: Session = Depends(get_session),
) -> list[PersonResponse]:
    """GET /api/faces — list all Person clusters with detection_count and cover thumbnail (FACE-02)."""
    persons = session.query(Person).all()
    result = []
    for p in persons:
        count = len(p.detections)
        # Derive cover thumbnail from first detection's file path (if any)
        cover_url: str | None = None
        if p.detections:
            first_det = p.detections[0]
            fp = first_det.file.path if first_det.file else ""
            if fp:
                cover_url = f"/api/image/serve?path={fp}"
        result.append(PersonResponse(
            id=p.id,
            name=p.name,
            detection_count=count,
            cover_thumbnail_url=cover_url,
        ))
    return result


@router.patch("/faces/{person_id}/name", dependencies=[Depends(get_current_user)])
def assign_name(
    person_id: int,
    body: AssignNameRequest,
    session: Session = Depends(get_session),
) -> PersonResponse:
    """PATCH /api/faces/{person_id}/name — assign a name to a Person (FACE-02)."""
    person = session.get(Person, person_id)
    if person is None:
        raise HTTPException(status_code=404, detail=f"Person {person_id} not found")
    person.name = body.name
    session.commit()
    session.refresh(person)
    count = len(person.detections)
    cover_url: str | None = None
    if person.detections:
        first_det = person.detections[0]
        fp = first_det.file.path if first_det.file else ""
        if fp:
            cover_url = f"/api/image/serve?path={fp}"
    return PersonResponse(
        id=person.id,
        name=person.name,
        detection_count=count,
        cover_thumbnail_url=cover_url,
    )


@router.get("/faces/{person_id}/detections", dependencies=[Depends(get_current_user)])
def list_detections(
    person_id: int,
    session: Session = Depends(get_session),
) -> list[FaceDetectionResponse]:
    """GET /api/faces/{person_id}/detections — list all FaceDetection rows for a Person (FACE-02)."""
    person = session.get(Person, person_id)
    if person is None:
        raise HTTPException(status_code=404, detail=f"Person {person_id} not found")
    result = []
    for det in person.detections:
        fp = det.file.path if det.file else ""
        result.append(FaceDetectionResponse(
            id=det.id,
            file_path=fp,
            bbox=det.bbox,
            det_score=det.det_score,
            confirmed=bool(det.confirmed),
            thumbnail_url=f"/api/image/serve?path={fp}",
        ))
    return result


@router.post("/faces/detections/{detection_id}/confirm", dependencies=[Depends(get_current_user)])
def confirm_detection(
    detection_id: int,
    session: Session = Depends(get_session),
) -> dict:
    """POST /api/faces/detections/{id}/confirm — set confirmed=1 (FACE-02)."""
    det = session.get(FaceDetection, detection_id)
    if det is None:
        raise HTTPException(status_code=404, detail=f"FaceDetection {detection_id} not found")
    det.confirmed = 1
    session.commit()
    return {"confirmed": True}


@router.delete("/faces/detections/{detection_id}/confirm", dependencies=[Depends(get_current_user)])
def reject_detection(
    detection_id: int,
    session: Session = Depends(get_session),
) -> dict:
    """DELETE /api/faces/detections/{id}/confirm — set confirmed=0 (reject) (FACE-02)."""
    det = session.get(FaceDetection, detection_id)
    if det is None:
        raise HTTPException(status_code=404, detail=f"FaceDetection {detection_id} not found")
    det.confirmed = 0
    session.commit()
    return {"confirmed": False}


@router.get("/faces/search", dependencies=[Depends(get_current_user)])
def name_search(
    name: str,
    session: Session = Depends(get_session),
) -> list[FaceSearchResponse]:
    """GET /api/faces/search?name=... — name-based face search (QURY-07)."""
    svc = _get_face_service()
    results: list[FaceSearchResult] = svc.search_by_name(name, session)
    return [
        FaceSearchResponse(
            file_path=r.file_path,
            person_name=r.person_name,
            bbox=r.bbox,
            det_score=r.det_score,
            score=r.score,
            thumbnail_url=r.thumbnail_url,
        )
        for r in results
    ]


@router.post("/faces/search/upload", dependencies=[Depends(get_current_user)])
async def upload_search(
    file: UploadFile = File(...),
    pfq: Annotated[PermissionFilteredQuery, Depends()] = None,
    limit: int = 20,
) -> list[FaceSearchResponse]:
    """POST /api/faces/search/upload — embedding-based face search from uploaded image (QURY-08).

    Accepts a multipart image upload. Extracts the highest-confidence face embedding
    using InsightFace and returns nearest matches from Qdrant face_embeddings.
    """
    data = await file.read()
    try:
        pil = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception:
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid image")

    # Save to temp file for cv2.imread
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
        pil.save(tmp.name, format="JPEG")
        tmp_path = tmp.name

    try:
        import cv2 as _cv2
        img = _cv2.imread(tmp_path)
    finally:
        if Path(tmp_path).exists():
            os.unlink(tmp_path)

    if img is None:
        raise HTTPException(status_code=400, detail="Could not decode image for face detection")

    face_app = _get_face_pipeline()
    faces = await run_in_threadpool(face_app.get, img)

    if not faces:
        return []

    # Use highest-confidence face
    best_face = max(faces, key=lambda f: f.det_score if hasattr(f, "det_score") else 0.0)
    embedding = best_face.normed_embedding.tolist()

    allowed = pfq.allowed_source_ids if pfq else []
    svc = _get_face_service()
    results: list[FaceSearchResult] = await run_in_threadpool(
        svc.search_by_embedding, embedding, allowed, limit
    )

    return [
        FaceSearchResponse(
            file_path=r.file_path,
            person_name=r.person_name,
            bbox=r.bbox,
            det_score=r.det_score,
            score=r.score,
            thumbnail_url=r.thumbnail_url,
        )
        for r in results
    ]


@router.post("/faces/cluster", status_code=202, dependencies=[Depends(get_current_user)])
def trigger_clustering(
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
) -> dict:
    """POST /api/faces/cluster — trigger HDBSCAN re-clustering. Returns 202 immediately."""
    qdrant = QdrantClient(
        host=os.getenv("QDRANT_HOST", "localhost"),
        port=int(os.getenv("QDRANT_PORT", "6333")),
    )
    svc = ClusteringService()
    background_tasks.add_task(svc.run, session, qdrant)
    return {"status": "accepted", "message": "Face clustering queued"}
