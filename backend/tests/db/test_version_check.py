import logging
import os
import pytest
from unittest.mock import patch, MagicMock
from sqlalchemy.orm import sessionmaker
from app.db.models import File, Chunk
from app.db import version_check as vc_module


def _make_session_factory(db_session):
    """Return a context-manager-compatible session factory wrapping the test session."""
    class FakeSessionLocal:
        def __enter__(self):
            return db_session
        def __exit__(self, *args):
            pass
    return FakeSessionLocal


def test_mismatch_warning(db_session, monkeypatch, caplog):
    # Seed: one chunk with a different model
    file = File(path="/x.txt", content_hash="h1", mtime=1.0, size=10)
    db_session.add(file)
    db_session.flush()
    db_session.add(Chunk(
        file_id=file.id,
        embedding_model_version="old-model",
        vector_id="v1",
        chunk_index=0,
    ))
    db_session.commit()

    monkeypatch.setenv("EMBEDDING_MODEL", "new-model")
    monkeypatch.setattr(vc_module, "SessionLocal", _make_session_factory(db_session))
    # Reload the module-level constant so it picks up the monkeypatched env var
    monkeypatch.setattr(vc_module, "CURRENT_EMBEDDING_MODEL", "new-model")

    with caplog.at_level(logging.WARNING, logger="app.db.version_check"):
        vc_module.check_embedding_model_version()

    assert any("MISMATCH" in r.message for r in caplog.records if r.levelno == logging.WARNING)


def test_no_mismatch(db_session, monkeypatch, caplog):
    file = File(path="/y.txt", content_hash="h2", mtime=2.0, size=20)
    db_session.add(file)
    db_session.flush()
    db_session.add(Chunk(
        file_id=file.id,
        embedding_model_version="nomic-embed-text",
        vector_id="v2",
        chunk_index=0,
    ))
    db_session.commit()

    monkeypatch.setattr(vc_module, "SessionLocal", _make_session_factory(db_session))
    monkeypatch.setattr(vc_module, "CURRENT_EMBEDDING_MODEL", "nomic-embed-text")

    with caplog.at_level(logging.INFO, logger="app.db.version_check"):
        vc_module.check_embedding_model_version()

    warning_records = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warning_records) == 0
    info_records = [r for r in caplog.records if r.levelno == logging.INFO]
    assert any("passed" in r.message.lower() for r in info_records)


def test_empty_db(db_session, monkeypatch, caplog):
    # No chunks at all
    monkeypatch.setattr(vc_module, "SessionLocal", _make_session_factory(db_session))
    monkeypatch.setattr(vc_module, "CURRENT_EMBEDDING_MODEL", "nomic-embed-text")

    with caplog.at_level(logging.INFO, logger="app.db.version_check"):
        vc_module.check_embedding_model_version()

    warning_records = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warning_records) == 0
