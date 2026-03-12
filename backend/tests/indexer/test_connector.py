"""Tests for LocalSourceConnector — SRCS-01, SRCS-03."""
import socket
import pytest
from pathlib import Path

from app.indexer.connector import LocalSourceConnector


def test_local_discover(db_session, sample_source, file_tree):
    """SRCS-01: discover() returns all eligible files under source.path."""
    sample_source.path = str(file_tree)
    db_session.flush()

    connector = LocalSourceConnector(source=sample_source, session=db_session)
    discovered = connector.discover()

    paths = {p.name for p in discovered}
    assert "doc.txt" in paths
    assert "code.py" in paths
    assert "nested.md" in paths
    assert len(discovered) == 3


def test_hostname_stamped(db_session, sample_source):
    """SRCS-03: Source.hostname is set to socket.gethostname() after first discover() call."""
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        (Path(tmpdir) / "file.txt").write_text("content")
        sample_source.path = tmpdir
        sample_source.hostname = None
        db_session.flush()

        connector = LocalSourceConnector(source=sample_source, session=db_session)
        connector.discover()

        assert sample_source.hostname == socket.gethostname()


def test_hostname_not_overwritten(db_session, sample_source):
    """Source.hostname is NOT overwritten if already set."""
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        (Path(tmpdir) / "file.txt").write_text("content")
        sample_source.path = tmpdir
        sample_source.hostname = "existing-host"
        db_session.flush()

        connector = LocalSourceConnector(source=sample_source, session=db_session)
        connector.discover()

        assert sample_source.hostname == "existing-host"
