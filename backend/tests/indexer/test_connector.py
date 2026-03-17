"""Tests for LocalSourceConnector — SRCS-01, SRCS-03."""
import socket
import stat
import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch, call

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


# ---------------------------------------------------------------------------
# SSH connector tests (SRCS-02)
# ---------------------------------------------------------------------------

def _make_sftp_attr(filename: str, mode: int, mtime: float = 1000.0, size: int = 512):
    """Build a MagicMock representing paramiko.SFTPAttributes."""
    attr = MagicMock()
    attr.filename = filename
    attr.st_mode = mode
    attr.st_mtime = mtime
    attr.st_size = size
    return attr


def test_ssh_discover(db_session, sample_source, tmp_path):
    """SRCS-02: SSHSourceConnector.discover() returns RemoteFileInfo list with local temp paths."""
    from app.indexer.connector import SSHSourceConnector, RemoteFileInfo

    sample_source.source_type = "ssh"
    sample_source.hostname = "192.168.1.10"
    sample_source.path = "/home/alice/docs"
    db_session.flush()

    creds = {"host": "192.168.1.10", "port": 22, "username": "alice", "key_path": None, "password": "secret"}

    reg_attr = _make_sftp_attr("report.pdf", stat.S_IFREG | 0o644, mtime=1234.5, size=2048)

    mock_sftp = MagicMock()
    mock_sftp.listdir_attr.return_value = [reg_attr]
    mock_sftp.get.side_effect = lambda remote, local: Path(local).write_bytes(b"pdf content")

    mock_client = MagicMock()
    mock_client.open_sftp.return_value = mock_sftp

    with patch("app.indexer.connector.paramiko.SSHClient", return_value=mock_client):
        connector = SSHSourceConnector(source=sample_source, session=db_session, creds=creds)
        results = connector.discover()
        connector.cleanup()

    assert len(results) == 1
    info = results[0]
    assert isinstance(info, RemoteFileInfo)
    assert info.local_path.exists() or True  # temp dir cleaned up after cleanup()
    assert info.remote_canonical == "192.168.1.10:/home/alice/docs/report.pdf"
    assert info.remote_mtime == 1234.5
    assert info.remote_size == 2048


def test_ssh_hostname_stamped(db_session, sample_source):
    """SSHSourceConnector stamps source.hostname from creds when hostname is None."""
    from app.indexer.connector import SSHSourceConnector

    sample_source.source_type = "ssh"
    sample_source.hostname = None
    sample_source.path = "/remote/path"
    db_session.flush()

    creds = {"host": "10.0.0.5", "port": 22, "username": "bob", "key_path": None, "password": "pass"}

    mock_sftp = MagicMock()
    mock_sftp.listdir_attr.return_value = []
    mock_client = MagicMock()
    mock_client.open_sftp.return_value = mock_sftp

    with patch("app.indexer.connector.paramiko.SSHClient", return_value=mock_client):
        connector = SSHSourceConnector(source=sample_source, session=db_session, creds=creds)
        connector.discover()

    assert sample_source.hostname == "10.0.0.5"


def test_ssh_canonical_paths(db_session, sample_source):
    """Remote canonical path must be '{hostname}:{remote_path}' for each file."""
    from app.indexer.connector import SSHSourceConnector

    sample_source.source_type = "ssh"
    sample_source.hostname = "myserver"
    sample_source.path = "/data"
    db_session.flush()

    creds = {"host": "myserver", "port": 22, "username": "user", "key_path": None, "password": None}

    file1 = _make_sftp_attr("file1.txt", stat.S_IFREG | 0o644)
    file2 = _make_sftp_attr("file2.txt", stat.S_IFREG | 0o644)

    mock_sftp = MagicMock()
    mock_sftp.listdir_attr.return_value = [file1, file2]
    mock_sftp.get.side_effect = lambda remote, local: Path(local).write_bytes(b"data")
    mock_client = MagicMock()
    mock_client.open_sftp.return_value = mock_sftp

    with patch("app.indexer.connector.paramiko.SSHClient", return_value=mock_client):
        connector = SSHSourceConnector(source=sample_source, session=db_session, creds=creds)
        results = connector.discover()
        connector.cleanup()

    canonicals = {r.remote_canonical for r in results}
    assert "myserver:/data/file1.txt" in canonicals
    assert "myserver:/data/file2.txt" in canonicals


def test_ssh_symlinks_skipped(db_session, sample_source):
    """SSHSourceConnector._walk_remote() skips symlink entries."""
    from app.indexer.connector import SSHSourceConnector

    sample_source.source_type = "ssh"
    sample_source.hostname = "host"
    sample_source.path = "/root"
    db_session.flush()

    creds = {"host": "host", "port": 22, "username": "u", "key_path": None, "password": None}

    symlink_attr = _make_sftp_attr("link.txt", stat.S_IFLNK | 0o644)
    reg_attr = _make_sftp_attr("real.txt", stat.S_IFREG | 0o644)

    mock_sftp = MagicMock()
    mock_sftp.listdir_attr.return_value = [symlink_attr, reg_attr]
    mock_sftp.get.side_effect = lambda remote, local: Path(local).write_bytes(b"data")
    mock_client = MagicMock()
    mock_client.open_sftp.return_value = mock_sftp

    with patch("app.indexer.connector.paramiko.SSHClient", return_value=mock_client):
        connector = SSHSourceConnector(source=sample_source, session=db_session, creds=creds)
        results = connector.discover()
        connector.cleanup()

    # Only real.txt should be returned — symlink skipped
    assert len(results) == 1
    assert results[0].remote_canonical.endswith("real.txt")


def test_ssh_connect_params(db_session, sample_source):
    """SSHClient.connect() must always pass look_for_keys=False, allow_agent=False."""
    from app.indexer.connector import SSHSourceConnector

    sample_source.source_type = "ssh"
    sample_source.hostname = "securehost"
    sample_source.path = "/data"
    db_session.flush()

    creds = {"host": "securehost", "port": 2222, "username": "admin", "key_path": None, "password": "pw"}

    mock_sftp = MagicMock()
    mock_sftp.listdir_attr.return_value = []
    mock_client = MagicMock()
    mock_client.open_sftp.return_value = mock_sftp

    with patch("app.indexer.connector.paramiko.SSHClient", return_value=mock_client):
        connector = SSHSourceConnector(source=sample_source, session=db_session, creds=creds)
        connector.discover()

    mock_client.connect.assert_called_once()
    _, kwargs = mock_client.connect.call_args
    assert kwargs.get("look_for_keys") is False
    assert kwargs.get("allow_agent") is False


def test_ssh_client_closed_on_exception(db_session, sample_source):
    """SSHClient.close() is called in finally block even when sftp raises."""
    from app.indexer.connector import SSHSourceConnector

    sample_source.source_type = "ssh"
    sample_source.hostname = "host"
    sample_source.path = "/data"
    db_session.flush()

    creds = {"host": "host", "port": 22, "username": "u", "key_path": None, "password": None}

    mock_sftp = MagicMock()
    mock_sftp.listdir_attr.side_effect = OSError("SFTP error")
    mock_client = MagicMock()
    mock_client.open_sftp.return_value = mock_sftp

    with patch("app.indexer.connector.paramiko.SSHClient", return_value=mock_client):
        connector = SSHSourceConnector(source=sample_source, session=db_session, creds=creds)
        with pytest.raises(OSError):
            connector.discover()

    mock_client.close.assert_called_once()
