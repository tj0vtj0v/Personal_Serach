import logging
import os
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.base import get_session
from app.db.models import Source
from app.auth.dependencies import get_current_user
from app.indexer.status import status_registry

logger = logging.getLogger(__name__)
router = APIRouter(tags=["indexer"], dependencies=[Depends(get_current_user)])


def _make_indexer_service(session: Session):
    """Construct IndexerService with production providers."""
    from app.providers.factory import get_embedding_provider
    from qdrant_client import QdrantClient
    from app.indexer.service import IndexerService
    from app.indexer.embedding import EmbedPipeline
    from app.extraction import ExtractorDispatcher

    embedder = get_embedding_provider()
    qdrant = QdrantClient(
        host=os.getenv("QDRANT_HOST", "localhost"),
        port=int(os.getenv("QDRANT_PORT", "6333")),
    )
    embed_pipeline = EmbedPipeline(qdrant_client=qdrant, embedder=embedder)
    extractor = ExtractorDispatcher()
    model_version = os.getenv("EMBEDDING_MODEL", "nomic-ai/nomic-embed-text-v1.5")
    from app.indexer.clip_pipeline import CLIPPipeline
    from app.indexer.face_pipeline import FacePipeline
    clip_pipeline = CLIPPipeline(qdrant_client=qdrant)
    # FacePipeline imports insightface inside __init__ to allow mocking in tests.
    # At runtime this triggers the buffalo_l model load (~326 MB download on first run).
    face_pipeline = FacePipeline(qdrant_client=qdrant, session=session)
    return IndexerService(
        session=session,
        extractor=extractor,
        embed_pipeline=embed_pipeline,
        embedding_model_version=model_version,
        clip_pipeline=clip_pipeline,
        face_pipeline=face_pipeline,
    )


@router.post("/index/run", status_code=202)
def trigger_full_index(
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
) -> dict:
    """Trigger a full index run for all sources. Returns 202 immediately."""
    service = _make_indexer_service(session)
    background_tasks.add_task(service.run_all_sources)
    return {"status": "accepted", "message": "Full index run queued"}


@router.post("/index/run/{source_id}", status_code=202)
def trigger_source_index(
    source_id: int,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
) -> dict:
    """Trigger an index run for a single source. Returns 202 immediately."""
    source = session.get(Source, source_id)
    if source is None:
        raise HTTPException(status_code=404, detail=f"Source {source_id} not found")
    service = _make_indexer_service(session)
    background_tasks.add_task(service.run_source, source_id)
    return {"status": "accepted", "message": f"Index run for source {source_id} queued"}


@router.get("/index/status")
def get_index_status() -> list[dict]:
    """Return per-source indexer status from the in-memory registry."""
    return [status.to_dict() for status in status_registry.values()]
