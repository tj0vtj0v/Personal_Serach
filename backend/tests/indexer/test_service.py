"""Tests for IndexerService — INDX-01, INDX-02, INDX-05."""
import uuid
import pytest
from pathlib import Path
from unittest.mock import MagicMock

from app.db.models import File, Chunk, Source
from app.extraction.base import ExtractionResult, ExtractedChunk


class MockEmbedPipeline:
    """Records upsert_chunk calls without needing a live Qdrant."""

    def __init__(self):
        self.calls: list[dict] = []  # list of {"file_id", "chunk_index", "text", "payload"}

    def upsert_chunk(self, file_id: int, chunk_index: int, text: str, payload: dict) -> str:
        self.calls.append(
            {"file_id": file_id, "chunk_index": chunk_index, "text": text, "payload": payload}
        )
        # Return deterministic UUID matching EmbedPipeline logic
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{file_id}:{chunk_index}"))


def make_mock_extractor(chunks: list[ExtractedChunk], mime_type: str = "text/plain"):
    """Build a mock ExtractorDispatcher that returns fixed chunks."""
    dispatcher = MagicMock()
    dispatcher.extract.return_value = ExtractionResult(
        file_path=Path("/fake"),
        mime_type=mime_type,
        chunks=chunks,
    )
    return dispatcher


def test_full_pipeline(db_session, sample_source, file_tree):
    """INDX-01: Full pipeline runs end-to-end on a file tree — extract, chunk, embed, upsert."""
    from app.indexer.service import IndexerService

    # Patch the source path to point at file_tree
    sample_source.path = str(file_tree)
    db_session.flush()

    chunks = [
        ExtractedChunk(text="hello world", chunk_index=0, metadata={}),
        ExtractedChunk(text="second chunk", chunk_index=1, metadata={}),
    ]
    mock_extractor = make_mock_extractor(chunks)
    mock_embed = MockEmbedPipeline()

    svc = IndexerService(
        session=db_session,
        extractor=mock_extractor,
        embed_pipeline=mock_embed,
        embedding_model_version="test-model",
    )
    result = svc.run_source(sample_source.id)

    # At least the 3 files in file_tree were discovered and embed was called
    assert mock_embed.calls, "Expected embed calls but got none"
    # Each call should produce a Chunk row
    chunk_rows = db_session.query(Chunk).all()
    assert len(chunk_rows) > 0, "No Chunk rows created"
    # vector_id must be set (the Qdrant point UUID)
    for row in chunk_rows:
        assert row.vector_id, "Chunk.vector_id must be set"
    # Stats dict returned
    assert "processed" in result


def test_no_raw_content_in_db(db_session, sample_source, file_tree):
    """INDX-02: No raw text is stored in SQLite Chunk or File rows after indexing."""
    from app.indexer.service import IndexerService

    sample_source.path = str(file_tree)
    db_session.flush()

    chunks = [ExtractedChunk(text="sensitive text content", chunk_index=0, metadata={})]
    mock_extractor = make_mock_extractor(chunks)
    mock_embed = MockEmbedPipeline()

    svc = IndexerService(
        session=db_session,
        extractor=mock_extractor,
        embed_pipeline=mock_embed,
        embedding_model_version="test-model",
    )
    svc.run_source(sample_source.id)

    # No Chunk model attribute should contain raw text
    for row in db_session.query(Chunk).all():
        # Chunk has: id, file_id, embedding_model_version, vector_id, chunk_index, created_at
        assert not hasattr(row, "text"), "Chunk model must not have a 'text' attribute"
        assert not hasattr(row, "content"), "Chunk model must not have a 'content' attribute"

    # File rows should not have content
    for row in db_session.query(File).all():
        assert not hasattr(row, "text"), "File model must not have a 'text' attribute"
        assert not hasattr(row, "content"), "File model must not have a 'content' attribute"

    # Payload passed to embed must not contain 'text' key
    for call in mock_embed.calls:
        assert "text" not in call["payload"], "Payload must not contain 'text' key (INDX-02)"


def test_incremental_skip(db_session, sample_file):
    """INDX-05: Unchanged file (mtime same) is skipped — zero embeds generated."""
    from app.indexer.service import IndexerService

    # sample_file already has mtime matching actual file on disk
    source = db_session.get(type(sample_file.source), sample_file.source_id)

    mock_extractor = MagicMock()
    mock_embed = MockEmbedPipeline()

    svc = IndexerService(
        session=db_session,
        extractor=mock_extractor,
        embed_pipeline=mock_embed,
        embedding_model_version="test-model",
    )

    # Point source at the directory containing sample_file
    sample_file_path = Path(sample_file.path)
    source.path = str(sample_file_path.parent)
    db_session.flush()

    result = svc.run_source(source.id)

    # No extraction or embed calls — file was skipped due to matching mtime
    mock_extractor.extract.assert_not_called()
    assert mock_embed.calls == [], "Expected zero embed calls for unchanged file"
    assert result["skipped"] >= 1


def test_mime_type_set_on_file(db_session, sample_source, file_tree):
    """INDX-02 + UI-09: File.mime_type is populated during indexing from ExtractionResult.mime_type."""
    from app.indexer.service import IndexerService

    sample_source.path = str(file_tree)
    db_session.flush()

    chunks = [ExtractedChunk(text="content", chunk_index=0, metadata={})]
    mock_extractor = make_mock_extractor(chunks, mime_type="text/plain")
    mock_embed = MockEmbedPipeline()

    svc = IndexerService(
        session=db_session,
        extractor=mock_extractor,
        embed_pipeline=mock_embed,
        embedding_model_version="test-model",
    )
    svc.run_source(sample_source.id)

    file_rows = db_session.query(File).all()
    assert file_rows, "No File rows created by indexer"
    for row in file_rows:
        assert row.mime_type == "text/plain", (
            f"File.mime_type must be set from ExtractionResult.mime_type; got {row.mime_type!r}"
        )


def test_clock_drift(db_session, sample_file):
    """INDX-05: mtime changed but hash same (clock drift) — mtime updated, no re-embed."""
    from app.indexer.service import IndexerService

    sample_file_path = Path(sample_file.path)
    original_mtime = sample_file.mtime

    # Simulate clock drift: update DB mtime to something different from actual
    # but keep content_hash matching actual file's hash
    from app.crawl.scanner import compute_hash
    actual_hash = compute_hash(sample_file_path)
    sample_file.content_hash = actual_hash
    sample_file.mtime = original_mtime - 100.0  # Different mtime — simulates clock drift
    db_session.flush()

    source = db_session.query(type(sample_file)).filter_by(id=sample_file.source_id).first()
    # Get the Source object
    from app.db.models import Source
    source = db_session.query(Source).filter_by(id=sample_file.source_id).first()
    source.path = str(sample_file_path.parent)
    db_session.flush()

    mock_extractor = MagicMock()
    mock_embed = MockEmbedPipeline()

    svc = IndexerService(
        session=db_session,
        extractor=mock_extractor,
        embed_pipeline=mock_embed,
        embedding_model_version="test-model",
    )
    result = svc.run_source(source.id)

    # No embedding calls — hash matched (clock drift)
    mock_extractor.extract.assert_not_called()
    assert mock_embed.calls == [], "Expected zero embed calls for clock-drift file"
    # mtime should be updated to actual file mtime
    db_session.refresh(sample_file)
    assert sample_file.mtime == sample_file_path.stat().st_mtime
    assert result["skipped"] >= 1


@pytest.mark.skip(reason="Wave 0 stub — CLIPPipeline wiring not yet implemented")
def test_image_file_triggers_clip():
    """IndexerService._process_file() routes image MIME type to CLIPPipeline.upsert_image()."""
    pass
