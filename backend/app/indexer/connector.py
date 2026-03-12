import socket
import logging
from pathlib import Path
from sqlalchemy.orm import Session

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
