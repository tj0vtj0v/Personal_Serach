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


def test_image_file_triggers_clip(db_session, sample_source, tmp_path):
    """IndexerService._process_file() routes image MIME type to CLIPPipeline.upsert_image()."""
    from app.indexer.service import IndexerService

    # Create a fake image file on disk
    img_path = tmp_path / "photo.jpg"
    img_path.write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 100)  # minimal JPEG header bytes

    sample_source.path = str(tmp_path)
    db_session.flush()

    # Mock extractor returns image/jpeg MIME with no text chunks
    mock_extractor = make_mock_extractor(chunks=[], mime_type="image/jpeg")
    mock_embed = MockEmbedPipeline()
    mock_clip = MagicMock()

    svc = IndexerService(
        session=db_session,
        extractor=mock_extractor,
        embed_pipeline=mock_embed,
        embedding_model_version="test-model",
        clip_pipeline=mock_clip,
    )
    svc._process_file(img_path, sample_source.id)

    # upsert_image must be called once with correct args
    mock_clip.upsert_image.assert_called_once()
    call_kwargs = mock_clip.upsert_image.call_args
    assert call_kwargs.kwargs["source_id"] == sample_source.id
    assert call_kwargs.kwargs["file_path"] == str(img_path)
    assert call_kwargs.kwargs["mime_type"] == "image/jpeg"

    # upsert_video_keyframes must NOT be called for image MIME type
    mock_clip.upsert_video_keyframes.assert_not_called()


def test_video_file_triggers_clip_keyframes(db_session, sample_source, tmp_path):
    """IndexerService._process_file() routes video/ MIME to CLIPPipeline.upsert_video_keyframes()."""
    from app.indexer.service import IndexerService

    vid_path = tmp_path / "movie.mp4"
    vid_path.write_bytes(b"\x00\x00\x00\x18ftyp" + b"\x00" * 100)  # minimal MP4 header

    sample_source.path = str(tmp_path)
    db_session.flush()

    mock_extractor = make_mock_extractor(chunks=[], mime_type="video/mp4")
    mock_embed = MockEmbedPipeline()
    mock_clip = MagicMock()
    # upsert_video_keyframes now returns (point_ids, kf_paths) tuple
    mock_clip.upsert_video_keyframes.return_value = ([], [])

    svc = IndexerService(
        session=db_session,
        extractor=mock_extractor,
        embed_pipeline=mock_embed,
        embedding_model_version="test-model",
        clip_pipeline=mock_clip,
    )
    svc._process_file(vid_path, sample_source.id)

    mock_clip.upsert_video_keyframes.assert_called_once()
    call_kwargs = mock_clip.upsert_video_keyframes.call_args
    assert call_kwargs.kwargs["source_id"] == sample_source.id
    assert call_kwargs.kwargs["file_path"] == str(vid_path)
    assert call_kwargs.kwargs["mime_type"] == "video/mp4"

    mock_clip.upsert_image.assert_not_called()


def test_video_keyframe_face_detection(db_session, sample_source, tmp_path):
    """EXTR-08: service Stage 5 calls face_pipeline.process_image() for each keyframe path."""
    from app.indexer.service import IndexerService

    vid_path = tmp_path / "faces.mp4"
    vid_path.write_bytes(b"\x00\x00\x00\x18ftyp" + b"\x00" * 100)

    sample_source.path = str(tmp_path)
    db_session.flush()

    mock_extractor = make_mock_extractor(chunks=[], mime_type="video/mp4")
    mock_embed = MockEmbedPipeline()
    mock_clip = MagicMock()
    mock_face = MagicMock()

    # Create actual temp files to simulate keyframe paths that service will unlink
    kf1 = tmp_path / "kf1.jpg"
    kf2 = tmp_path / "kf2.jpg"
    kf1.write_bytes(b"\xff\xd8\xff")
    kf2.write_bytes(b"\xff\xd8\xff")
    fake_kf_paths = [str(kf1), str(kf2)]

    mock_clip.upsert_video_keyframes.return_value = (["pid1", "pid2"], fake_kf_paths)

    svc = IndexerService(
        session=db_session,
        extractor=mock_extractor,
        embed_pipeline=mock_embed,
        embedding_model_version="test-model",
        clip_pipeline=mock_clip,
        face_pipeline=mock_face,
    )
    svc._process_file(vid_path, sample_source.id)

    # face_pipeline.process_image must be called once per keyframe path
    assert mock_face.process_image.call_count == 2
    called_paths = [c.kwargs["file_path"] for c in mock_face.process_image.call_args_list]
    assert str(kf1) in called_paths
    assert str(kf2) in called_paths

    # Temp files must be unlinked after processing
    assert not kf1.exists(), "kf1.jpg must be unlinked after face processing"
    assert not kf2.exists(), "kf2.jpg must be unlinked after face processing"


def test_video_keyframe_cleanup_without_face_pipeline(db_session, sample_source, tmp_path):
    """EXTR-08: keyframe temp files are unlinked even when face_pipeline=None."""
    from app.indexer.service import IndexerService

    vid_path = tmp_path / "no_face.mp4"
    vid_path.write_bytes(b"\x00\x00\x00\x18ftyp" + b"\x00" * 100)

    sample_source.path = str(tmp_path)
    db_session.flush()

    mock_extractor = make_mock_extractor(chunks=[], mime_type="video/mp4")
    mock_embed = MockEmbedPipeline()
    mock_clip = MagicMock()

    kf1 = tmp_path / "kf_nf1.jpg"
    kf1.write_bytes(b"\xff\xd8\xff")
    mock_clip.upsert_video_keyframes.return_value = (["pid1"], [str(kf1)])

    svc = IndexerService(
        session=db_session,
        extractor=mock_extractor,
        embed_pipeline=mock_embed,
        embedding_model_version="test-model",
        clip_pipeline=mock_clip,
        # No face_pipeline
    )
    svc._process_file(vid_path, sample_source.id)

    # Temp file must be cleaned up even without face pipeline
    assert not kf1.exists(), "kf_nf1.jpg must be unlinked even with face_pipeline=None"


def test_extracted_images_trigger_clip_upsert(db_session, sample_source, tmp_path):
    """IndexerService._process_file() calls upsert_extracted_image for each ImageItem."""
    from app.indexer.service import IndexerService
    from app.extraction.base import ImageItem

    pdf_path = tmp_path / "doc.pdf"
    pdf_path.write_bytes(b"%PDF-1.4" + b"\x00" * 100)

    sample_source.path = str(tmp_path)
    db_session.flush()

    img_items = [
        ImageItem(data=b"\xff\xd8\xff", ext="jpeg", source_page=1, source_shape="img0"),
        ImageItem(data=b"\xff\xd8\xff", ext="jpeg", source_page=2, source_shape="img1"),
    ]
    dispatcher = MagicMock()
    from app.extraction.base import ExtractionResult
    dispatcher.extract.return_value = ExtractionResult(
        file_path=pdf_path,
        mime_type="application/pdf",
        chunks=[],
        extracted_images=img_items,
    )

    mock_embed = MockEmbedPipeline()
    mock_clip = MagicMock()

    svc = IndexerService(
        session=db_session,
        extractor=dispatcher,
        embed_pipeline=mock_embed,
        embedding_model_version="test-model",
        clip_pipeline=mock_clip,
    )
    svc._process_file(pdf_path, sample_source.id)

    assert mock_clip.upsert_extracted_image.call_count == 2


def test_clip_skipped_when_none(db_session, sample_source, tmp_path):
    """IndexerService._process_file() does not call CLIP when clip_pipeline=None."""
    from app.indexer.service import IndexerService

    img_path = tmp_path / "photo.jpg"
    img_path.write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 100)

    sample_source.path = str(tmp_path)
    db_session.flush()

    mock_extractor = make_mock_extractor(chunks=[], mime_type="image/jpeg")
    mock_embed = MockEmbedPipeline()

    # No clip_pipeline — backward-compatible default
    svc = IndexerService(
        session=db_session,
        extractor=mock_extractor,
        embed_pipeline=mock_embed,
        embedding_model_version="test-model",
    )
    # Should not raise and CLIP stage is silently skipped
    svc._process_file(img_path, sample_source.id)


def test_delete_file_vectors_empty_list():
    """delete_file_vectors with empty list makes no Qdrant call."""
    from app.indexer.embedding import EmbedPipeline

    mock_client = MagicMock()
    pipeline = EmbedPipeline.__new__(EmbedPipeline)
    pipeline._client = mock_client
    pipeline.delete_file_vectors([])
    mock_client.delete.assert_not_called()


def test_delete_file_vectors_calls_qdrant():
    """delete_file_vectors with non-empty list calls qdrant_client.delete with PointIdsList."""
    from app.indexer.embedding import EmbedPipeline
    from qdrant_client.models import PointIdsList

    mock_client = MagicMock()
    pipeline = EmbedPipeline.__new__(EmbedPipeline)
    pipeline._client = mock_client

    vector_ids = ["uuid-1", "uuid-2", "uuid-3"]
    pipeline.delete_file_vectors(vector_ids)

    mock_client.delete.assert_called_once()
    call_kwargs = mock_client.delete.call_args
    assert call_kwargs.kwargs.get("collection_name") == "text_chunks"
    selector = call_kwargs.kwargs.get("points_selector")
    assert isinstance(selector, PointIdsList)
    assert selector.points == vector_ids


# ---------------------------------------------------------------------------
# SRCS-02: SSH dispatch, deletion detection, canonical path storage
# ---------------------------------------------------------------------------

def test_stale_file_removed(db_session, sample_source):
    """Deletion detection: stale File row removed when not in discovered set."""
    from app.indexer.service import IndexerService
    from unittest.mock import patch

    # Seed a stale File row in the DB
    stale = File(
        path="stale_canonical_path",
        content_hash="deadbeef",
        mtime=1000.0,
        size=100,
        source_id=sample_source.id,
    )
    db_session.add(stale)
    db_session.commit()
    db_session.refresh(stale)
    stale_id = stale.id

    mock_extractor = MagicMock()
    mock_embed = MagicMock()
    mock_embed.upsert_chunk.return_value = str(uuid.uuid4())
    mock_embed.delete_file_vectors = MagicMock()

    # Mock LocalSourceConnector to return no files (empty discovery)
    mock_connector = MagicMock()
    mock_connector.discover.return_value = []

    with patch("app.indexer.service.LocalSourceConnector", return_value=mock_connector):
        svc = IndexerService(
            session=db_session,
            extractor=mock_extractor,
            embed_pipeline=mock_embed,
            embedding_model_version="test-model",
        )
        result = svc.run_source(sample_source.id)

    # Stale file must be gone from DB
    gone = db_session.get(File, stale_id)
    assert gone is None, "Stale File row must be deleted after run_source()"
    assert result["deleted"] == 1, f"Expected deleted=1 in stats; got {result}"


def test_ssh_source_dispatch(db_session):
    """SSH source_type routes to SSHSourceConnector, not LocalSourceConnector."""
    from app.indexer.service import IndexerService
    from unittest.mock import patch

    ssh_source = Source(
        path="/remote/docs",
        source_type="ssh",
        is_public=False,
        hostname="myhost",
    )
    db_session.add(ssh_source)
    db_session.commit()
    db_session.refresh(ssh_source)

    mock_extractor = MagicMock()
    mock_embed = MagicMock()
    mock_embed.upsert_chunk.return_value = str(uuid.uuid4())
    mock_embed.delete_file_vectors = MagicMock()

    mock_ssh_connector = MagicMock()
    mock_ssh_connector.discover.return_value = []

    mock_local_connector = MagicMock()

    with patch("app.indexer.service.SSHSourceConnector", return_value=mock_ssh_connector) as mock_ssh_cls, \
         patch("app.indexer.service.LocalSourceConnector", return_value=mock_local_connector) as mock_local_cls, \
         patch("app.indexer.service.load_ssh_creds", return_value={"host": "myhost", "username": "user"}):
        svc = IndexerService(
            session=db_session,
            extractor=mock_extractor,
            embed_pipeline=mock_embed,
            embedding_model_version="test-model",
        )
        svc.run_source(ssh_source.id)

    # SSHSourceConnector must be used
    mock_ssh_cls.assert_called_once()
    # LocalSourceConnector must NOT be instantiated for an SSH source
    mock_local_cls.assert_not_called()
    mock_ssh_connector.discover.assert_called_once()


def test_ssh_canonical_path_stored(db_session, sample_source, tmp_path):
    """_process_file stores remote_canonical (not temp path) in File.path for SSH files."""
    from app.indexer.service import IndexerService
    from app.indexer.connector import RemoteFileInfo

    # Create an actual temp file for the local_path
    tmp_file = tmp_path / "somefile.txt"
    tmp_file.write_text("remote content")

    remote_info = RemoteFileInfo(
        local_path=tmp_file,
        remote_canonical="myhost:/remote/docs/somefile.txt",
        remote_mtime=9999.0,
        remote_size=14,
    )

    chunks = [ExtractedChunk(text="remote content", chunk_index=0, metadata={})]
    mock_extractor = make_mock_extractor(chunks)
    mock_embed = MockEmbedPipeline()

    svc = IndexerService(
        session=db_session,
        extractor=mock_extractor,
        embed_pipeline=mock_embed,
        embedding_model_version="test-model",
    )
    svc._process_file(tmp_file, sample_source.id, canonical_path=remote_info.remote_canonical)

    file_row = db_session.query(File).filter_by(source_id=sample_source.id).first()
    assert file_row is not None, "File row must be created"
    assert file_row.path == "myhost:/remote/docs/somefile.txt", (
        f"File.path must be canonical path, not temp path; got {file_row.path!r}"
    )
