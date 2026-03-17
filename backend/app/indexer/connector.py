import socket
import stat
import logging
import tempfile
from dataclasses import dataclass
from pathlib import Path
from sqlalchemy.orm import Session

import paramiko

from app.db.models import Source
from app.crawl.scanner import FileScanner
from app.crawl.config import DEFAULT_EXCLUSIONS

logger = logging.getLogger(__name__)


class LocalSourceConnector:
    """Discovers files from a local Source record. Sets hostname on first run."""

    def __init__(self, source: Source, session: Session) -> None:
        self._source = source
        self._session = session

    def discover(self) -> list[Path]:
        """Return all eligible files under source.path. Sets hostname if absent."""
        if self._source.hostname is None:
            self._source.hostname = socket.gethostname()
            self._session.flush()
            logger.debug("Stamped hostname=%s on source_id=%d", self._source.hostname, self._source.id)
        scanner = FileScanner(exclusions=list(DEFAULT_EXCLUSIONS))
        return scanner.scan(Path(self._source.path))


@dataclass
class RemoteFileInfo:
    """Metadata for a single file discovered over SSH."""

    local_path: Path       # temp file path for I/O (extraction, hashing)
    remote_canonical: str  # "{hostname}:{remote_path}" stored in File.path
    remote_mtime: float    # SFTPAttributes.st_mtime for _needs_reindex
    remote_size: int       # SFTPAttributes.st_size


class SSHSourceConnector:
    """Discovers and downloads files from a remote Source via SSH/SFTP.

    Parameters
    ----------
    source:
        The Source ORM record (source_type="ssh").
    session:
        Active SQLAlchemy session — used to flush hostname stamp.
    creds:
        Credential dict with keys: host, port, username, key_path (str|None),
        password (str|None).  Loaded by ssh_creds.load_ssh_creds().
    """

    def __init__(self, source: Source, session: Session, creds: dict) -> None:
        self._source = source
        self._session = session
        self._creds = creds
        self._tmpdir: tempfile.TemporaryDirectory | None = None

    def discover(self) -> list[RemoteFileInfo]:
        """Return RemoteFileInfo for every regular file under source.path.

        Downloads each file into a private TemporaryDirectory so callers can
        read content without a live SSH connection.  Call cleanup() when done.
        """
        self._tmpdir = tempfile.TemporaryDirectory(prefix="pssearch_ssh_")
        tmp_root = Path(self._tmpdir.name)

        creds = self._creds
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        try:
            connect_kwargs: dict = dict(
                hostname=creds["host"],
                port=creds.get("port", 22),
                username=creds["username"],
                look_for_keys=False,
                allow_agent=False,
            )
            if creds.get("key_path"):
                connect_kwargs["key_filename"] = creds["key_path"]
            if creds.get("password"):
                connect_kwargs["password"] = creds["password"]

            client.connect(**connect_kwargs)

            # Stamp hostname on first run
            if self._source.hostname is None:
                self._source.hostname = creds["host"]
                self._session.flush()
                logger.debug(
                    "Stamped hostname=%s on source_id=%d",
                    self._source.hostname,
                    self._source.id,
                )

            sftp = client.open_sftp()
            results: list[RemoteFileInfo] = []
            try:
                self._walk_remote(sftp, self._source.path, tmp_root, results)
            finally:
                sftp.close()
        finally:
            client.close()

        return results

    def cleanup(self) -> None:
        """Remove the temporary directory created by discover()."""
        if self._tmpdir is not None:
            self._tmpdir.cleanup()
            self._tmpdir = None

    def _walk_remote(
        self,
        sftp: paramiko.SFTPClient,
        remote_path: str,
        tmp: Path,
        results: list[RemoteFileInfo],
    ) -> None:
        """Recursively walk remote_path via SFTP, appending RemoteFileInfo to results."""
        for attr in sftp.listdir_attr(remote_path):
            if attr.filename in DEFAULT_EXCLUSIONS:
                continue

            mode = attr.st_mode or 0
            remote_child = f"{remote_path}/{attr.filename}"

            if stat.S_ISLNK(mode):
                # Skip symlinks for safety
                logger.debug("Skipping symlink: %s", remote_child)
                continue

            if stat.S_ISDIR(mode):
                self._walk_remote(sftp, remote_child, tmp, results)
                continue

            if stat.S_ISREG(mode):
                # Preserve relative structure inside tmp dir
                rel = remote_child.lstrip("/")
                local_path = tmp / rel
                local_path.parent.mkdir(parents=True, exist_ok=True)
                sftp.get(remote_child, str(local_path))
                results.append(
                    RemoteFileInfo(
                        local_path=local_path,
                        remote_canonical=f"{self._source.hostname}:{remote_child}",
                        remote_mtime=float(attr.st_mtime or 0),
                        remote_size=int(attr.st_size or 0),
                    )
                )
