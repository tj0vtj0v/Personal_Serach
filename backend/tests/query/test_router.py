"""Query router tests — QURY-04, UI-08.

Tests cover:
- GET /api/search/stream yields SSE token events from Ollama, then event=done
- GET /api/search/stream with perspective=a and perspective=b use different prompts
- POST /api/open-folder calls subprocess.run with /select, flag
- POST /api/search returns ranked SearchHit list
- GET /api/search/facets returns distinct sources and mime_types
"""
import subprocess
from unittest.mock import patch, MagicMock

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.auth.dependencies import get_current_user
from app.auth.permissions import PermissionFilteredQuery
from app.query.service import SearchHit


class _FakeUser:
    """Minimal stand-in for User to satisfy get_current_user override."""
    id = 1
    username = "testuser"
    is_active = True
    is_admin = False


def _mock_user():
    return _FakeUser()


class _FakePFQ:
    """Minimal PermissionFilteredQuery override — returns fixed allowed_source_ids."""
    allowed_source_ids = [1, 2]


def _mock_pfq():
    return _FakePFQ()


def _make_fake_hits() -> list[SearchHit]:
    return [
        SearchHit(
            file_path="/data/test.txt",
            chunk_index=0,
            source_id=1,
            mime_type="text/plain",
            snippet="This is a test snippet about widgets.",
            rerank_score=0.85,
            source="local",
        )
    ]


@pytest.fixture()
def client():
    """TestClient with auth and PermissionFilteredQuery overridden."""
    app.dependency_overrides[get_current_user] = _mock_user
    app.dependency_overrides[PermissionFilteredQuery] = _mock_pfq
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.clear()


def test_search_stream_yields_sse_token_events(client):
    """GET /api/search/stream?q=... yields SSE events with event='token'.
    Each event data is a string token from Ollama.
    Stream ends with event='done'."""
    fake_hits = _make_fake_hits()

    async def _fake_generate(**kwargs):
        for token in ["Hello", " ", "world"]:
            yield {"response": token}

    mock_ollama = MagicMock()
    mock_ollama.generate = _fake_generate

    with (
        patch("app.query.router._query_service") as mock_qs,
        patch("app.query.router.ollama.AsyncClient", return_value=mock_ollama),
    ):
        mock_qs.search.return_value = fake_hits
        mock_qs.is_relevant.return_value = True

        with client.stream("GET", "/api/search/stream?q=test+query") as response:
            assert response.status_code == 200
            assert "text/event-stream" in response.headers.get("content-type", "")
            lines = []
            for line in response.iter_lines():
                lines.append(line)

    # Parse SSE events: lines like "event: token\ndata: Hello"
    events = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("event:"):
            event_type = line.split(":", 1)[1].strip()
            data = ""
            i += 1
            if i < len(lines) and lines[i].startswith("data:"):
                data = lines[i].split(":", 1)[1].strip()
            events.append({"event": event_type, "data": data})
        i += 1

    token_events = [e for e in events if e["event"] == "token"]
    done_events = [e for e in events if e["event"] == "done"]

    assert len(token_events) >= 1, "Expected at least one 'token' SSE event"
    assert len(done_events) == 1, "Expected exactly one 'done' SSE event"
    # tokens should compose "Hello world"
    combined = "".join(e["data"] for e in token_events)
    assert "Hello" in combined


def test_search_stream_yields_two_perspectives(client):
    """GET /api/search/stream?q=...&perspective=a and perspective=b both work.
    Perspective A focuses on relevance; perspective B on chronological/provenance.
    Each perspective calls build_prompt with a different strategy."""
    fake_hits = _make_fake_hits()

    captured_prompts = []

    async def _fake_generate(**kwargs):
        captured_prompts.append(kwargs.get("prompt", ""))
        yield {"response": "answer"}

    mock_ollama = MagicMock()
    mock_ollama.generate = _fake_generate

    with (
        patch("app.query.router._query_service") as mock_qs,
        patch("app.query.router.ollama.AsyncClient", return_value=mock_ollama),
    ):
        mock_qs.search.return_value = fake_hits
        mock_qs.is_relevant.return_value = True

        with client.stream("GET", "/api/search/stream?q=test&perspective=a") as r:
            assert r.status_code == 200
            for _ in r.iter_lines():
                pass

        with client.stream("GET", "/api/search/stream?q=test&perspective=b") as r:
            assert r.status_code == 200
            for _ in r.iter_lines():
                pass

    assert len(captured_prompts) == 2, "Expected two generate calls (one per perspective)"
    # perspective=a and perspective=b should produce different prompts
    assert captured_prompts[0] != captured_prompts[1], (
        "Perspective a and b must generate different prompts"
    )


def test_open_folder_calls_subprocess_with_select_flag(client):
    """POST /api/open-folder {path: str} calls subprocess.run(['explorer.exe', '/select,', path])
    with check=False. Returns 200 {ok: true}."""
    with patch("app.query.router.subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0)
        response = client.post(
            "/api/open-folder",
            json={"path": "C:/Users/test/document.pdf"},
        )

    assert response.status_code == 200
    data = response.json()
    assert data.get("ok") is True

    mock_run.assert_called_once()
    call_args = mock_run.call_args
    cmd = call_args[0][0]  # first positional arg is the command list
    assert cmd[0] == "explorer.exe", "Must call explorer.exe"
    assert "/select," in cmd, "Must use /select, flag"
    assert "C:/Users/test/document.pdf" in cmd, "Must include the requested path"
    # check=False is required
    assert call_args.kwargs.get("check") is False, "Must pass check=False"


from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.db.base import get_session
from app.db.models import Base, Source, File


@pytest.fixture()
def client_with_db():
    """TestClient with in-memory DB, auth, and PFQ overrides for facets testing."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=True)

    def override_session():
        with factory() as s:
            yield s

    app.dependency_overrides[get_current_user] = _mock_user
    app.dependency_overrides[PermissionFilteredQuery] = _mock_pfq
    app.dependency_overrides[get_session] = override_session

    # Seed: one source + two files (one with mime_type, one NULL)
    with factory() as seed:
        src = Source(id=1, path="/mnt/data", source_type="local", is_public=False)
        seed.add(src)
        seed.flush()
        seed.add(File(
            path="/mnt/data/a.pdf",
            content_hash="abc",
            mtime=1.0,
            size=100,
            source_id=1,
            mime_type="application/pdf",
        ))
        seed.add(File(
            path="/mnt/data/b.txt",
            content_hash="def",
            mtime=2.0,
            size=50,
            source_id=1,
            mime_type=None,
        ))
        seed.commit()

    with TestClient(app, raise_server_exceptions=True) as c:
        yield c

    app.dependency_overrides.clear()


def test_search_facets_returns_mime_types(client_with_db):
    """GET /api/search/facets returns mime_types from files table — never hardcoded empty list.
    Only non-null mime_types for permitted sources are included."""
    response = client_with_db.get("/api/search/facets")
    assert response.status_code == 200
    data = response.json()
    assert "mime_types" in data, "facets response must include mime_types key"
    assert "sources" in data, "facets response must include sources key"
    # application/pdf is present (non-null); None row must be excluded
    assert "application/pdf" in data["mime_types"], (
        "mime_types must include application/pdf for seeded file"
    )
    # NULL mime_type must not appear in results
    assert None not in data["mime_types"], "None values must be filtered from mime_types"
    assert len(data["mime_types"]) == 1, "Only 1 distinct non-null mime_type was seeded"
