"""Shared fixtures for the query test package."""
import pytest
from unittest.mock import MagicMock, AsyncMock
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

from app.db.models import Base, Source, User


@pytest.fixture()
def db_session() -> Session:
    """In-memory SQLite with StaticPool — required for shared in-memory DB."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    session = factory()
    yield session
    session.close()


@pytest.fixture()
def mock_qdrant_client():
    """Mock QdrantClient. query_points returns a mock result with .points list."""
    client = MagicMock()
    mock_point = MagicMock()
    mock_point.score = 0.85
    mock_point.payload = {
        "file_path": "/data/test.txt",
        "file_id": 1,
        "source_id": 1,
        "chunk_index": 0,
        "mime_type": "text/plain",
        "chunk_metadata": {"page": 0},
    }
    result = MagicMock()
    result.points = [mock_point]
    client.query_points.return_value = result
    return client


@pytest.fixture()
def mock_cross_encoder():
    """Mock CrossEncoder. rank() returns list of {"score": float, "corpus_id": int}."""
    encoder = MagicMock()
    encoder.rank.return_value = [{"score": 0.9, "corpus_id": 0}]
    return encoder


@pytest.fixture()
def mock_ollama_client():
    """Mock ollama.AsyncClient. generate() returns async iterable of chunk dicts."""
    client = AsyncMock()
    async def _fake_generate(**kwargs):
        for token in ["Hello", " ", "world"]:
            yield {"response": token}
    client.generate = _fake_generate
    return client


@pytest.fixture()
def mock_embedder():
    """Returns deterministic 4-dim dense vector for any text."""
    embedder = MagicMock()
    embedder.embed.return_value = [[0.1, 0.2, 0.3, 0.4]]
    return embedder


@pytest.fixture()
def allowed_source_ids():
    return [1, 2]
