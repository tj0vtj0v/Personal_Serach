"""Image search router — QURY-05 (text-to-image) + QURY-06 (image-to-image).

Endpoints:
  POST /image-search              — search images by text description
  POST /image-search/similar      — find visually similar images by upload
  GET  /image/serve               — serve an image file (browsers block file://)

All search endpoints require authentication (get_current_user) and enforce
source visibility via PermissionFilteredQuery.
The serve endpoint requires authentication only (no source filter — file path is
already validated to exist on disk; source-scoped access enforced by search results).
"""
from __future__ import annotations

import io
import logging
import os
import tempfile
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel
from qdrant_client import QdrantClient
from qdrant_client.http.exceptions import UnexpectedResponse

from app.auth.dependencies import get_current_user
from app.auth.permissions import PermissionFilteredQuery
from app.query.image_service import ImageQueryService, ImageSearchResult

logger = logging.getLogger(__name__)

router = APIRouter(tags=["image-search"])

# ---------------------------------------------------------------------------
# Module-level singleton (lazy) — same pattern as query/router.py
# ---------------------------------------------------------------------------

_image_query_service: ImageQueryService | None = None


def _make_image_query_service() -> ImageQueryService:
    qdrant = QdrantClient(
        host=os.getenv("QDRANT_HOST", "localhost"),
        port=int(os.getenv("QDRANT_PORT", "6333")),
    )
    return ImageQueryService(qdrant_client=qdrant)


def _get_image_service() -> ImageQueryService:
    global _image_query_service
    if _image_query_service is None:
        _image_query_service = _make_image_query_service()
    return _image_query_service


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------

class ImageSearchRequest(BaseModel):
    q: str
    limit: int = 20


class ImageSearchResponse(BaseModel):
    file_path: str
    mime_type: str
    frame_index: int
    frame_time_sec: float | None
    score: float
    source_id: int
    thumbnail_url: str  # /api/image/serve?path=...


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/image-search", dependencies=[Depends(get_current_user)])
async def image_search(
    body: ImageSearchRequest,
    pfq: Annotated[PermissionFilteredQuery, Depends()],
) -> list[ImageSearchResponse]:
    """POST /api/image-search — text-to-image CLIP search (QURY-05)."""
    svc = _get_image_service()
    try:
        results: list[ImageSearchResult] = await run_in_threadpool(
            svc.search_by_text, body.q, pfq.allowed_source_ids, body.limit
        )
    except UnexpectedResponse as e:
        if e.status_code == 404:
            return []  # collection not yet created (no images indexed)
        raise
    return [
        ImageSearchResponse(
            file_path=r.file_path,
            mime_type=r.mime_type,
            frame_index=r.frame_index,
            frame_time_sec=r.frame_time_sec,
            score=r.score,
            source_id=r.source_id,
            thumbnail_url=f"/api/image/serve?path={r.file_path}",
        )
        for r in results
    ]


@router.post("/image-search/similar", dependencies=[Depends(get_current_user)])
async def image_similar(
    file: UploadFile = File(...),
    pfq: Annotated[PermissionFilteredQuery, Depends()] = None,
    limit: int = 20,
) -> list[ImageSearchResponse]:
    """POST /api/image-search/similar — image-to-image CLIP search (QURY-06).

    Accepts a multipart image upload. Saves to a temp file (fastembed requires
    file paths, not bytes/PIL objects). Cleans up temp file after embedding.
    """
    data = await file.read()
    # Validate it's a readable image
    try:
        pil = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception:
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid image")

    # Write to temp file — fastembed ImageEmbedding accepts file paths only
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
        pil.save(tmp.name, format="JPEG")
        tmp_path = tmp.name

    try:
        svc = _get_image_service()
        results: list[ImageSearchResult] = await run_in_threadpool(
            svc.search_by_image, tmp_path, pfq.allowed_source_ids if pfq else [], limit
        )
    except UnexpectedResponse as e:
        os.unlink(tmp_path)
        if e.status_code == 404:
            return []  # collection not yet created (no images indexed)
        raise
    finally:
        if Path(tmp_path).exists():
            os.unlink(tmp_path)

    return [
        ImageSearchResponse(
            file_path=r.file_path,
            mime_type=r.mime_type,
            frame_index=r.frame_index,
            frame_time_sec=r.frame_time_sec,
            score=r.score,
            source_id=r.source_id,
            thumbnail_url=f"/api/image/serve?path={r.file_path}",
        )
        for r in results
    ]


@router.get("/image/serve")
def serve_image(
    path: str,
    _user=Depends(get_current_user),
) -> FileResponse:
    """GET /api/image/serve?path=... — serve image file from disk.

    Required because browsers block <img src="file://..."> for security reasons.
    Requires auth cookie — unauthenticated users cannot access indexed images.
    Path must exist and be a file; returns 404 otherwise.
    """
    p = Path(path)
    if not p.exists() or not p.is_file():
        raise HTTPException(status_code=404, detail="Image not found")
    return FileResponse(str(p))
