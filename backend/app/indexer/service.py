import logging
import os
from datetime import datetime
from pathlib import Path
from sqlalchemy.orm import Session

from app.extraction import ExtractorDispatcher, ExtractionResult
from app.db.models import Source, File, Chunk
from app.crawl.scanner import compute_hash
from app.indexer.connector import LocalSourceConnector, SSHSourceConnector, RemoteFileInfo
from app.indexer.ssh_creds import load_ssh_creds
from app.indexer.embedding import EmbedPipeline
from app.indexer.clip_pipeline import CLIPPipeline
from app.indexer.face_pipeline import FacePipeline
from app.indexer.status import IndexRunStatus, status_registry

logger = logging.getLogger(__name__)


class IndexerService:
    def __init__(
        self,
        session: Session,
        extractor: ExtractorDispatcher,
        embed_pipeline: EmbedPipeline,
        embedding_model_version: str = "unknown",
        clip_pipeline: CLIPPipeline | None = None,
        face_pipeline: FacePipeline | None = None,
    ) -> None:
        self._session = session
        self._extractor = extractor
        self._embed = embed_pipeline
        self._model_version = embedding_model_version
        self._clip = clip_pipeline  # None until Phase 14 is wired into the router
        self._face = face_pipeline  # None until Phase 15 is wired into the router

    def run_source(self, source_id: int) -> dict:
        """Run full 9-stage pipeline for one source. Returns stats dict."""
        source = self._session.get(Source, source_id)
        if source is None:
            return {"error": f"Source {source_id} not found"}

        # Update status registry
        status = status_registry.setdefault(source_id, IndexRunStatus(source_id=source_id))
        status.is_running = True
        status.processed = status.skipped = status.errors = 0

        # Stage 1: Discovery — dispatch by source_type
        if source.source_type == "ssh":
            creds = load_ssh_creds(source.id)
            connector = SSHSourceConnector(source, self._session, creds=creds)
        else:
            connector = LocalSourceConnector(source, self._session)

        files = connector.discover()

        # Deletion detection: compute canonical paths for discovered files
        if source.source_type == "ssh":
            discovered_canonical = {info.remote_canonical for info in files}
        else:
            discovered_canonical = {str(p) for p in files}

        stale_files = (
            self._session.query(File)
            .filter_by(source_id=source_id)
            .filter(File.path.notin_(discovered_canonical))
            .all()
        )
        deleted_count = 0
        for stale in stale_files:
            stale_chunks = self._session.query(Chunk).filter_by(file_id=stale.id).all()
            vector_ids = [c.vector_id for c in stale_chunks if c.vector_id]
            if vector_ids:
                self._embed.delete_file_vectors(vector_ids)
            self._session.delete(stale)
            deleted_count += 1
        self._session.flush()

        for file_item in files:
            if isinstance(file_item, RemoteFileInfo):
                file_path = file_item.local_path
                canonical_path = file_item.remote_canonical
                remote_meta = (file_item.remote_mtime, file_item.remote_size)
            else:
                file_path = file_item
                canonical_path = str(file_path)
                remote_meta = None
            try:
                skipped = self._process_file(
                    file_path, source_id,
                    canonical_path=canonical_path,
                    remote_meta=remote_meta,
                )
                if skipped:
                    status.skipped += 1
                else:
                    status.processed += 1
            except Exception as exc:
                logger.warning("Indexer error on %s: %s", file_path, exc)
                status.errors += 1

        self._session.commit()
        status.is_running = False
        status.last_run = datetime.utcnow()

        if hasattr(connector, "cleanup"):
            connector.cleanup()

        result = status.to_dict()
        result["deleted"] = deleted_count
        return result

    def run_all_sources(self) -> list[dict]:
        """Run pipeline for all registered sources."""
        sources = self._session.query(Source).all()
        return [self.run_source(source.id) for source in sources]

    def _process_file(
        self,
        file_path: Path,
        source_id: int,
        canonical_path: str | None = None,
        remote_meta: tuple[float, int] | None = None,
    ) -> bool:
        """Process one file through all pipeline stages. Returns True if skipped."""
        stored_path = canonical_path or str(file_path)
        file_record = self._session.query(File).filter_by(path=stored_path).first()

        remote_mtime = remote_meta[0] if remote_meta is not None else None
        if not self._needs_reindex(file_path, file_record, remote_mtime=remote_mtime):
            return True  # skipped

        # Stage 2–3: Extraction (includes OCR internally via ExtractorDispatcher)
        result: ExtractionResult = self._extractor.extract(file_path)
        if result.error:
            raise RuntimeError(f"Extraction failed: {result.error}")

        if file_record is None:
            if remote_meta is not None:
                mtime = remote_meta[0]
                size = remote_meta[1]
                content_hash = compute_hash(file_path)
            else:
                stat = file_path.stat()
                mtime = stat.st_mtime
                size = stat.st_size
                content_hash = compute_hash(file_path)
            file_record = File(
                path=stored_path,
                content_hash=content_hash,
                mtime=mtime,
                size=size,
                source_id=source_id,
                mime_type=result.mime_type,
            )
            self._session.add(file_record)
            self._session.flush()  # Assign file_record.id

        # Stage 4: CLIP image/video embedding (EXTR-06, EXTR-07)
        _kf_paths: list[str] = []
        if self._clip is not None:
            if result.mime_type and result.mime_type.startswith("image/"):
                self._clip.upsert_image(
                    file_id=file_record.id,
                    source_id=source_id,
                    file_path=stored_path,
                    mime_type=result.mime_type,
                )
            elif result.mime_type and result.mime_type.startswith("video/"):
                _kf_point_ids, _kf_paths = self._clip.upsert_video_keyframes(
                    file_id=file_record.id,
                    source_id=source_id,
                    file_path=stored_path,
                    mime_type=result.mime_type,
                )
            # Handle images extracted from PDFs / Office docs (result.extracted_images is populated
            # by PDFExtractor and OfficeExtractor)
            for img_item in result.extracted_images:
                self._clip.upsert_extracted_image(
                    file_id=file_record.id,
                    source_id=source_id,
                    parent_file_path=stored_path,
                    img_item=img_item,
                )

        # Stage 5: Face detection + ArcFace embedding (EXTR-08 — images + video keyframes)
        if self._face is not None:
            if result.mime_type and result.mime_type.startswith("image/"):
                self._face.process_image(
                    file_id=file_record.id,
                    source_id=source_id,
                    file_path=stored_path,
                )
            # Video keyframe face detection — process each saved keyframe temp path
            for kf_path in _kf_paths:
                self._face.process_image(
                    file_id=file_record.id,
                    source_id=source_id,
                    file_path=kf_path,
                )
        # Always clean up keyframe temp files regardless of face pipeline availability
        for kf_path in _kf_paths:
            try:
                os.unlink(kf_path)
            except OSError:
                pass

        # Delete stale chunks before re-indexing (avoids orphaned Chunk rows)
        self._session.query(Chunk).filter_by(file_id=file_record.id).delete()
        self._session.flush()

        # Stages 6–9: Chunk → embed → upsert → metadata
        for chunk in result.chunks:
            payload = {
                "file_id": file_record.id,
                "source_id": source_id,
                "file_path": stored_path,
                "chunk_index": chunk.chunk_index,
                "mime_type": result.mime_type,
                "chunk_metadata": chunk.metadata,
                # No "text" key — INDX-02
            }
            point_id = self._embed.upsert_chunk(
                file_id=file_record.id,
                chunk_index=chunk.chunk_index,
                text=chunk.text,
                payload=payload,
            )
            chunk_row = Chunk(
                file_id=file_record.id,
                embedding_model_version=self._model_version,
                vector_id=point_id,
                chunk_index=chunk.chunk_index,
            )
            self._session.add(chunk_row)

        return False  # not skipped

    def _needs_reindex(
        self,
        path: Path,
        file_record: "File | None",
        remote_mtime: float | None = None,
    ) -> bool:
        """Return True if file must be re-extracted and re-embedded."""
        if file_record is None:
            return True
        if remote_mtime is not None:
            # SSH source: use remote mtime; re-index if mtime == 0 (unknown) or changed
            if remote_mtime == 0.0:
                return True  # Unknown mtime: always re-index
            if file_record.mtime == remote_mtime:
                return False
            current_hash = compute_hash(path)
            if current_hash == file_record.content_hash:
                file_record.mtime = remote_mtime
                return False
            file_record.content_hash = current_hash
            file_record.mtime = remote_mtime
            return True
        # Local source: original stat()-based logic
        stat = path.stat()
        if file_record.mtime == stat.st_mtime:
            return False  # Fast path: unchanged
        current_hash = compute_hash(path)
        if current_hash == file_record.content_hash:
            file_record.mtime = stat.st_mtime  # Clock drift: update mtime only
            return False
        file_record.content_hash = current_hash
        file_record.mtime = stat.st_mtime
        return True
