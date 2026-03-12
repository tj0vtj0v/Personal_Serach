"""Shared fixtures for the indexer test package."""
import pytest
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool  # Required: in-memory SQLite needs StaticPool

from app.db.models import Base, Source, File
from app.providers.base import EmbeddingProvider, VectorDBProvider


@pytest.fixture()
def db_session() -> Session:
    """In-memory SQLite session. StaticPool ensures all connections share the same DB."""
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


class MockEmbeddingProvider:
    """Returns deterministic 4-dim vectors for any input."""
    model_name = "mock-embed"

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[0.1, 0.2, 0.3, 0.4] for _ in texts]


class MockVectorDBProvider:
    """In-memory upsert store — records calls for assertion."""
    def __init__(self):
        self.upserted: list[dict] = []

    def upsert(self, collection: str, ids: list[str], vectors: list[list[float]], payloads: list[dict]) -> None:
        for uid, vec, payload in zip(ids, vectors, payloads):
            self.upserted.append({"id": uid, "vector": vec, "payload": payload})

    def search(self, collection: str, query_vector: list[float], limit: int) -> list[dict]:
        return []

    def ensure_collection(self, collection: str, vector_size: int) -> None:
        pass


@pytest.fixture()
def mock_embedder() -> MockEmbeddingProvider:
    return MockEmbeddingProvider()


@pytest.fixture()
def mock_vector_db() -> MockVectorDBProvider:
    return MockVectorDBProvider()


@pytest.fixture()
def sample_source(db_session: Session) -> Source:
    """A persisted Source record with source_type='local'."""
    source = Source(path="/tmp/test_source", source_type="local", is_public=False)
    db_session.add(source)
    db_session.commit()
    db_session.refresh(source)
    return source


@pytest.fixture()
def sample_file(db_session: Session, sample_source: Source, tmp_path: Path) -> File:
    """A persisted File record pointing to a real file on disk."""
    f = tmp_path / "sample.txt"
    f.write_text("Hello world content for testing.")
    file_record = File(
        path=str(f),
        content_hash="abc123",
        mtime=f.stat().st_mtime,
        size=f.stat().st_size,
        source_id=sample_source.id,
    )
    db_session.add(file_record)
    db_session.commit()
    db_session.refresh(file_record)
    return file_record


@pytest.fixture()
def file_tree(tmp_path: Path) -> Path:
    """A small file tree under tmp_path for connector discovery tests."""
    (tmp_path / "doc.txt").write_text("document content")
    (tmp_path / "code.py").write_text("def foo(): pass")
    subdir = tmp_path / "subdir"
    subdir.mkdir()
    (subdir / "nested.md").write_text("# heading")
    return tmp_path
