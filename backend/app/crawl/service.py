import logging
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from sqlalchemy.orm import Session
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.crawl.scanner import FileScanner, compute_hash
from app.db.models import File, IndexRun

logger = logging.getLogger(__name__)


@dataclass
class CrawlStats:
    new: int = 0
    modified: int = 0
    deleted: int = 0
    unchanged: int = 0
    errors: int = 0

    def to_dict(self) -> dict:
        return {
            "new": self.new,
            "modified": self.modified,
            "deleted": self.deleted,
            "unchanged": self.unchanged,
            "errors": self.errors,
        }


class CrawlService:
    def __init__(self, session: Session) -> None:
        self._session = session

    def crawl(self, roots: list[Path], exclusions: list[str] | None = None) -> dict:
        """Execute a full crawl over given root paths. Returns stats dict.

        Args:
            roots: List of root directories to scan.
            exclusions: Optional list of exclusion patterns. When not provided,
                        defaults to DEFAULT_EXCLUSIONS from config.
        """
        from app.crawl.config import DEFAULT_EXCLUSIONS

        if exclusions is None:
            exclusions = list(DEFAULT_EXCLUSIONS)

        run = IndexRun(started_at=datetime.utcnow(), status="running")
        self._session.add(run)
        self._session.commit()

        stats = CrawlStats()
        scanned_paths: set[str] = set()

        try:
            found_files = self._scan_paths(roots, exclusions)

            # Load existing DB records into a dict for O(1) lookup
            existing: dict[str, File] = {
                row.path: row
                for row in self._session.query(File).all()
            }

            for filepath in found_files:
                norm_path = str(filepath)
                scanned_paths.add(norm_path)
                try:
                    stat = filepath.stat()
                    db_record = existing.get(norm_path)

                    if db_record is None:
                        # New file — must hash
                        content_hash = compute_hash(filepath)
                        self._upsert_file(norm_path, content_hash, stat.st_mtime, stat.st_size)
                        stats.new += 1
                    elif db_record.mtime == stat.st_mtime:
                        # Fast path — mtime unchanged, skip hashing
                        stats.unchanged += 1
                    else:
                        # mtime changed — verify with hash
                        content_hash = compute_hash(filepath)
                        if content_hash == db_record.content_hash:
                            # Clock drift — content same, update mtime to avoid repeat hashing
                            self._upsert_file(norm_path, content_hash, stat.st_mtime, stat.st_size)
                            stats.unchanged += 1
                        else:
                            self._upsert_file(norm_path, content_hash, stat.st_mtime, stat.st_size)
                            stats.modified += 1
                except OSError as e:
                    logger.warning("Error processing %s: %s", filepath, e)
                    stats.errors += 1

            self._session.flush()

            # Delete files that are no longer on disk
            db_paths = {row.path for row in self._session.query(File.path).all()}
            deleted_paths = db_paths - scanned_paths
            if deleted_paths:
                self._session.query(File).filter(
                    File.path.in_(deleted_paths)
                ).delete(synchronize_session="fetch")
                stats.deleted = len(deleted_paths)

            run.status = "completed"
        except Exception:
            run.status = "failed"
            logger.exception("Crawl failed")
            raise
        finally:
            run.finished_at = datetime.utcnow()
            run.stats = stats.to_dict()
            self._session.commit()

        logger.info(
            "Crawl complete: new=%d modified=%d deleted=%d unchanged=%d errors=%d",
            stats.new, stats.modified, stats.deleted, stats.unchanged, stats.errors,
        )
        return stats.to_dict()

    def _scan_paths(self, roots: list[Path], exclusions: list[str]) -> list[Path]:
        """Scan all root directories and return found file paths.

        This method is separated to allow monkeypatching in tests.
        """
        scanner = FileScanner(exclusions=exclusions)
        return scanner.scan_many(roots)

    def _upsert_file(self, path: str, content_hash: str, mtime: float, size: int) -> None:
        stmt = sqlite_insert(File).values(
            path=path,
            content_hash=content_hash,
            mtime=mtime,
            size=size,
            updated_at=datetime.utcnow(),
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["path"],
            set_={
                "content_hash": stmt.excluded.content_hash,
                "mtime": stmt.excluded.mtime,
                "size": stmt.excluded.size,
                "updated_at": stmt.excluded.updated_at,
            },
        )
        self._session.execute(stmt)
