import fnmatch
import hashlib
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def compute_hash(path: Path) -> str:
    """Streaming SHA-256 hash via hashlib.file_digest (Python 3.11+). Never loads full file."""
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


class FileScanner:
    def __init__(self, exclusions: list[str]) -> None:
        self._exclusions = exclusions

    def scan(self, root: Path) -> list[Path]:
        """Recursively discover all non-excluded files under a single root path.

        Returns a list of resolved Path objects. Directories matching any
        exclusion pattern are pruned entirely (never descended). Files matching
        any exclusion pattern are skipped. Permission errors are logged and skipped.
        """
        return self._scan_root(root)

    def scan_many(self, roots: list[Path]) -> list[Path]:
        """Recursively discover all non-excluded files under multiple root paths.

        Returns the union of files from all root trees as resolved Path objects.
        Directories matching any exclusion pattern are pruned (never descended).
        Files matching any exclusion pattern are skipped.
        Permission errors are logged and skipped.
        """
        found: list[Path] = []
        for root in roots:
            found.extend(self._scan_root(root))
        return found

    def _scan_root(self, root: Path) -> list[Path]:
        results: list[Path] = []

        def on_error(err: OSError) -> None:
            logger.warning("Scan error skipped: %s", err)

        for dirpath, dirs, files in root.walk(on_error=on_error):
            # CRITICAL: in-place slice assignment — reassignment has no effect on Path.walk()
            dirs[:] = [
                d for d in dirs
                if not any(fnmatch.fnmatch(d, pat) for pat in self._exclusions)
            ]
            for filename in files:
                if any(fnmatch.fnmatch(filename, pat) for pat in self._exclusions):
                    continue
                filepath = dirpath / filename
                try:
                    results.append(filepath.resolve())
                except OSError as e:
                    logger.warning("Resolve error on %s: %s", filepath, e)
        return results
