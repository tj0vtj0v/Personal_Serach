import logging
from datetime import datetime
from pathlib import Path
from sqlalchemy.orm import Session

from app.extraction import ExtractorDispatcher, ExtractionResult
from app.db.models import Source, File, Chunk
from app.crawl.scanner import compute_hash
from app.indexer.connector import LocalSourceConnector
from app.indexer.embedding import EmbedPipeline
from app.indexer.status import IndexRunStatus, status_registry

logger = logging.getLogger(__name__)


class IndexerService:
    def __init__(
        self,
        session: Session,
        extractor: ExtractorDispatcher,
        embed_pipeline: EmbedPipeline,
        embedding_model_version: str = "unknown",
    ) -> None:
        self._session = session
        self._extractor = extractor
        self._embed = embed_pipeline
        self._model_version = embedding_model_version

    def run_source(self, source_id: int) -> dict:
        """Run full 9-stage pipeline for one source. Returns stats dict."""
        source = self._session.get(Source, source_id)
        if source is None:
            return {"error": f"Source {source_id} not found"}

        # Update status registry
        status = status_registry.setdefault(source_id, IndexRunStatus(source_id=source_id))
        status.is_running = True
        status.processed = status.skipped = status.errors = 0

        # Stage 1: Discovery (also stamps hostname via connector)
        connector = LocalSourceConnector(source, self._session)
        files = connector.discover()

        for file_path in files:
            try:
                skipped = self._process_file(file_path, source_id)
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
        return status.to_dict()

    def run_all_sources(self) -> list[dict]:
        """Run pipeline for all registered sources."""
        sources = self._session.query(Source).all()
        return [self.run_source(source.id) for source in sources]

    def _process_file(self, file_path: Path, source_id: int) -> bool:
        """Process one file through all pipeline stages. Returns True if skipped."""
        file_record = self._session.query(File).filter_by(path=str(file_path)).first()

        if not self._needs_reindex(file_path, file_record):
            return True  # skipped

        # Stage 2–3: Extraction (includes OCR internally via ExtractorDispatcher)
        result: ExtractionResult = self._extractor.extract(file_path)
        if result.error:
            raise RuntimeError(f"Extraction failed: {result.error}")

        # Stages 4–5: CLIP/face — pass-through stubs (Phases 14–15)

        if file_record is None:
            stat = file_path.stat()
            file_record = File(
                path=str(file_path),
                content_hash=compute_hash(file_path),
                mtime=stat.st_mtime,
                size=stat.st_size,
                source_id=source_id,
                mime_type=result.mime_type,
            )
            self._session.add(file_record)
            self._session.flush()  # Assign file_record.id

        # Delete stale chunks before re-indexing (avoids orphaned Chunk rows)
        self._session.query(Chunk).filter_by(file_id=file_record.id).delete()
        self._session.flush()

        # Stages 6–9: Chunk → embed → upsert → metadata
        for chunk in result.chunks:
            payload = {
                "file_id": file_record.id,
                "source_id": source_id,
                "file_path": str(file_path),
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

    def _needs_reindex(self, path: Path, file_record: "File | None") -> bool:
        """Return True if file must be re-extracted and re-embedded."""
        if file_record is None:
            return True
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
