"""Query FastAPI router — QURY-04, UI-08.

Endpoints:
  POST /search          — hybrid search, returns ranked SearchHit list
  GET  /search/stream   — SSE streaming Ollama answer with perspective a|b
  GET  /search/facets   — distinct sources + mime_types filtered by permissions
  POST /open-folder     — open Windows Explorer with file selected

All endpoints require authentication via cookie (get_current_user dependency).
Qdrant calls are wrapped in run_in_threadpool — event loop not blocked.
"""
from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path
from typing import Annotated

import ollama
from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.permissions import PermissionFilteredQuery
from app.db.base import get_session
from app.db.models import File, Source
from app.query.service import QueryService, SearchHit

logger = logging.getLogger(__name__)

router = APIRouter(tags=["query"], dependencies=[Depends(get_current_user)])


# ---------------------------------------------------------------------------
# Module-level QueryService singleton (lazy-initialised on first request)
# Tests override _query_service directly via monkeypatch or module-level patch.
# ---------------------------------------------------------------------------

_query_service: QueryService | None = None


def _make_query_service() -> QueryService:
    """Construct QueryService with production providers."""
    from app.providers.factory import get_embedding_provider
    from qdrant_client import QdrantClient

    embedder = get_embedding_provider()
    qdrant = QdrantClient(
        host=os.getenv("QDRANT_HOST", "localhost"),
        port=int(os.getenv("QDRANT_PORT", "6333")),
    )
    return QueryService(qdrant_client=qdrant, embedder=embedder)


def _get_query_service() -> QueryService:
    """Return (or lazily create) the module-level QueryService singleton."""
    global _query_service
    if _query_service is None:
        _query_service = _make_query_service()
    return _query_service


# ---------------------------------------------------------------------------
# Prompt builders — two perspectives
# ---------------------------------------------------------------------------

def build_prompt_a(query: str, hits: list[SearchHit]) -> str:
    """Perspective A: focus on relevance to the query."""
    context_parts = []
    for i, hit in enumerate(hits, 1):
        filename = Path(hit.file_path).name
        context_parts.append(f"[{i}] {filename}: {hit.snippet}")
    context = "\n\n".join(context_parts)
    return f"Given these document excerpts, answer: {query}\n\n{context}"


def build_prompt_b(query: str, hits: list[SearchHit]) -> str:
    """Perspective B: focus on chronological/provenance context."""
    context_parts = []
    for i, hit in enumerate(hits, 1):
        filename = Path(hit.file_path).name
        context_parts.append(f"[{i}] {filename}: {hit.snippet}")
    context = "\n\n".join(context_parts)
    return (
        f"Describe the provenance and timeline of information related to: {query}\n\n{context}"
    )


def _build_prompt(query: str, hits: list[SearchHit], perspective: str) -> str:
    if perspective == "b":
        return build_prompt_b(query, hits)
    return build_prompt_a(query, hits)


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------

class SearchRequest(BaseModel):
    q: str


class SearchHitResponse(BaseModel):
    file_path: str
    filename: str
    chunk_index: int
    source_id: int
    mime_type: str
    snippet: str
    rerank_score: float
    source: str


class OpenFolderRequest(BaseModel):
    path: str


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/search")
def search(
    body: SearchRequest,
    pfq: Annotated[PermissionFilteredQuery, Depends()],
) -> list[SearchHitResponse]:
    """POST /api/search — hybrid ranked search.

    Returns ranked SearchHit list. Falls back to web results if local hits
    are below RELEVANCE_THRESHOLD.
    """
    svc = _get_query_service()
    hits = svc.search(body.q, pfq.allowed_source_ids)

    if not svc.is_relevant(hits):
        hits = svc.web_fallback_search(body.q)

    return [
        SearchHitResponse(
            file_path=h.file_path,
            filename=Path(h.file_path).name,
            chunk_index=h.chunk_index,
            source_id=h.source_id,
            mime_type=h.mime_type,
            snippet=h.snippet,
            rerank_score=h.rerank_score,
            source=h.source,
        )
        for h in hits
    ]


@router.get("/search/stream", response_class=EventSourceResponse)
async def search_stream(
    q: str,
    pfq: Annotated[PermissionFilteredQuery, Depends()],
    perspective: str = "a",
):
    """GET /api/search/stream — SSE streaming Ollama answer.

    Yields ServerSentEvent(event='token') per Ollama token.
    Ends with ServerSentEvent(event='done').
    If local results are not relevant: yields event='fallback' then done.
    Qdrant is sync — called inside run_in_threadpool.

    FastAPI 0.135+ treats async-generator endpoints as SSE when
    response_class=EventSourceResponse is set.
    """
    svc = _get_query_service()
    hits: list[SearchHit] = await run_in_threadpool(svc.search, q, pfq.allowed_source_ids)

    if not svc.is_relevant(hits):
        yield ServerSentEvent(data="[NO_LOCAL_RESULTS]", event="fallback")
        yield ServerSentEvent(data="[DONE]", event="done")
        return

    prompt = _build_prompt(q, hits, perspective)
    ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    ollama_model = os.getenv("OLLAMA_MODEL", "llama3.2")
    client = ollama.AsyncClient(host=ollama_host)
    async for chunk in client.generate(
        model=ollama_model, prompt=prompt, stream=True
    ):
        token = chunk.get("response", "")
        if token:
            yield ServerSentEvent(data=token, event="token")
    yield ServerSentEvent(data="[DONE]", event="done")


@router.get("/search/facets")
def search_facets(
    pfq: Annotated[PermissionFilteredQuery, Depends()],
    session: Annotated[Session, Depends(get_session)],
) -> dict:
    """GET /api/search/facets — distinct sources and mime_types.

    Filtered to pfq.allowed_source_ids.
    Returns {"sources": [{"id": int, "path": str}], "mime_types": [str]}
    """
    allowed = pfq.allowed_source_ids

    sources_rows = (
        session.execute(
            select(Source.id, Source.path).where(Source.id.in_(allowed))
        )
        .all()
    )
    sources = [{"id": row.id, "path": row.path} for row in sources_rows]

    mime_type_rows = (
        session.execute(
            select(File.mime_type)
            .where(File.source_id.in_(allowed), File.mime_type.isnot(None))
            .distinct()
        )
        .scalars()
        .all()
    )
    mime_types = sorted(mime_type_rows)

    return {"sources": sources, "mime_types": mime_types}


@router.post("/open-folder")
def open_folder(
    body: OpenFolderRequest,
) -> dict:
    """POST /api/open-folder — open Windows Explorer with the file selected.

    Calls subprocess.run(['explorer.exe', '/select,', path], check=False).
    Returns {"ok": True}.
    """
    subprocess.run(["explorer.exe", "/select,", str(body.path)], check=False)
    return {"ok": True}
