"""
RED-phase tests for CrawlService upsert, delete, and index_runs (CRAWL-03, CRAWL-04).
Imports are placed inside function bodies so pytest can collect the file
even before app/crawl/service.py exists (ImportError deferred to test runtime).
"""
import pytest
from pathlib import Path


def test_unchanged_skipped(db_session, file_tree):
    """Second crawl on same files produces new=0, modified=0, unchanged=N."""
    from app.crawl.service import CrawlService  # ImportError until plan 03

    service = CrawlService(db_session)
    # First crawl
    service.crawl([file_tree])
    # Second crawl — nothing changed on disk
    stats = service.crawl([file_tree])

    assert stats["new"] == 0
    assert stats["modified"] == 0
    assert stats["unchanged"] > 0


def test_modified_file_updates_hash(db_session, file_tree):
    """Change file content, re-crawl: file shows modified=1 with updated content_hash."""
    from app.crawl.service import CrawlService  # ImportError until plan 03
    from app.db.models import File

    service = CrawlService(db_session)
    service.crawl([file_tree])

    # Modify one file
    target = file_tree / "docs" / "notes.txt"
    original_hash = db_session.query(File).filter_by(path=str(target.resolve())).one().content_hash
    target.write_text("completely new content")

    stats = service.crawl([file_tree])

    assert stats["modified"] == 1
    new_hash = db_session.query(File).filter_by(path=str(target.resolve())).one().content_hash
    assert new_hash != original_hash


def test_deleted_file_removed(db_session, file_tree):
    """Delete file from disk, re-crawl: File row gone from DB;
    cascade removes associated Chunk rows."""
    from app.crawl.service import CrawlService  # ImportError until plan 03
    from app.db.models import File, Chunk

    service = CrawlService(db_session)
    service.crawl([file_tree])

    # Find the notes.txt file record and attach a Chunk to it
    target = file_tree / "docs" / "notes.txt"
    file_row = db_session.query(File).filter_by(path=str(target.resolve())).one()
    chunk = Chunk(
        file_id=file_row.id,
        embedding_model_version="test-model-v1",
        vector_id="vec-001",
        chunk_index=0,
    )
    db_session.add(chunk)
    db_session.commit()

    # Delete the file from disk
    target.unlink()

    stats = service.crawl([file_tree])

    assert stats["deleted"] == 1
    # File row must be gone
    assert db_session.query(File).filter_by(path=str(target.resolve())).first() is None
    # Chunk must be cascade-deleted
    assert db_session.query(Chunk).filter_by(vector_id="vec-001").first() is None


def test_index_run_stats(db_session, file_tree):
    """After crawl, IndexRun row exists with correct stats dict keys
    (new, modified, deleted, unchanged, errors) and status='completed'."""
    from app.crawl.service import CrawlService  # ImportError until plan 03
    from app.db.models import IndexRun

    service = CrawlService(db_session)
    service.crawl([file_tree])

    run = db_session.query(IndexRun).order_by(IndexRun.id.desc()).first()
    assert run is not None
    assert run.status == "completed"
    assert run.finished_at is not None
    assert run.stats is not None
    for key in ("new", "modified", "deleted", "unchanged", "errors"):
        assert key in run.stats, f"Missing stats key: {key}"


def test_index_run_failure(db_session, tmp_path, monkeypatch):
    """If crawl raises an exception, IndexRun status='failed' and finished_at is set."""
    from app.crawl.service import CrawlService  # ImportError until plan 03
    from app.db.models import IndexRun

    service = CrawlService(db_session)

    # Patch the internal scan to raise an exception
    def boom(*args, **kwargs):
        raise RuntimeError("simulated scan failure")

    monkeypatch.setattr(service, "_scan_paths", boom)

    with pytest.raises(RuntimeError, match="simulated scan failure"):
        service.crawl([tmp_path])

    run = db_session.query(IndexRun).order_by(IndexRun.id.desc()).first()
    assert run is not None
    assert run.status == "failed"
    assert run.finished_at is not None
