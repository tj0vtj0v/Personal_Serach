#!/usr/bin/env python3
"""Ingest and index configured document directories into the vector database."""

import os
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from common.config import AppConfig, get_config_path, load_app_config, resolve_configured_paths
from common.embedding_service import EmbeddingService
from database.chunk_store import delete_chunks_not_in, replace_file_chunks
from ingestion.data_ingestor import DataIngestor
from indexing.data_indexer import DataIndexer
from database.src.db.models import Base

INDEXING_LOCK_ID = 4202402


def ensure_database():
    """Create the vector extension and tables if they don't exist."""
    from sqlalchemy import create_engine, text

    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        print("Error: DATABASE_URL is not set")
        sys.exit(1)

    engine = create_engine(database_url, pool_pre_ping=True)
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.execute(text("ALTER TABLE IF EXISTS chunks ADD COLUMN IF NOT EXISTS metadata JSONB NOT NULL DEFAULT '{}'::jsonb"))
        conn.commit()
    Base.metadata.create_all(engine)
    with engine.connect() as conn:
        conn.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_chunks_embedding_hnsw "
            "ON chunks USING hnsw (embedding vector_cosine_ops)"
        ))
        conn.commit()
    print("Database schema ready")


@contextmanager
def indexing_lock() -> Iterator[bool]:
    """Take a PostgreSQL advisory lock so only one indexing run is active."""
    from sqlalchemy import create_engine, text

    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        print("Error: DATABASE_URL is not set")
        sys.exit(1)

    engine = create_engine(database_url, pool_pre_ping=True)
    with engine.connect() as conn:
        acquired = conn.scalar(
            text("SELECT pg_try_advisory_lock(:lock_id)"),
            {"lock_id": INDEXING_LOCK_ID},
        )
        try:
            yield bool(acquired)
        finally:
            if acquired:
                conn.execute(
                    text("SELECT pg_advisory_unlock(:lock_id)"),
                    {"lock_id": INDEXING_LOCK_ID},
                )
                conn.commit()


def load_pipeline_config() -> tuple[AppConfig, Path]:
    """Load indexing, retrieval, and generation config from JSON."""
    config_path = get_config_path()
    try:
        return load_app_config(config_path), config_path
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}")
        sys.exit(1)


def load_document_directories(config: AppConfig, config_path: Path) -> list[Path]:
    """Resolve configured document directories."""
    base_dir = config_path.resolve().parent
    dirs = resolve_configured_paths(config.indexing.document_directories, base_dir)
    for docs_dir in dirs:
        if not docs_dir.is_dir():
            print(f"Error: configured document directory does not exist: {docs_dir}")
            sys.exit(1)
    return dirs


def load_document_files(config: AppConfig, config_path: Path) -> list[Path]:
    """Resolve configured individual document files."""
    base_dir = config_path.resolve().parent
    files = resolve_configured_paths(config.indexing.document_files, base_dir)
    for file_path in files:
        if not file_path.is_file():
            print(f"Error: configured document file does not exist: {file_path}")
            sys.exit(1)
    return files


def find_document_files(
    document_dirs: list[Path],
    document_files: list[Path],
    supported_extensions: list[str],
) -> list[Path]:
    """Find supported documents recursively, de-duplicating overlapping dirs."""
    seen = set()
    files = []

    for file_path in document_files:
        if file_path.suffix.lower() not in supported_extensions:
            print(f"Error: configured document file has unsupported extension: {file_path}")
            sys.exit(1)
        seen.add(file_path)
        files.append(file_path)

    for docs_dir in document_dirs:
        for file_path in sorted(docs_dir.rglob("*")):
            if not file_path.is_file() or file_path.suffix.lower() not in supported_extensions:
                continue

            resolved = file_path.resolve()
            if resolved in seen:
                continue

            seen.add(resolved)
            files.append(resolved)

    return files


def main():
    config, config_path = load_pipeline_config()
    document_dirs = load_document_directories(config, config_path)
    document_files = load_document_files(config, config_path)

    ensure_database()

    with indexing_lock() as lock_acquired:
        if not lock_acquired:
            print("Indexing is already running; skipping this run.")
            return

        embedding_service = EmbeddingService()
        ingestor = DataIngestor()
        indexer = DataIndexer(embedding_service, config.indexing)

        files = find_document_files(
            document_dirs,
            document_files,
            config.indexing.supported_extensions,
        )
        current_file_paths = [str(file_path) for file_path in files]
        delete_chunks_not_in(current_file_paths)

        if not files:
            configured_dirs = ", ".join(str(path) for path in document_dirs)
            print(f"No PDF or DOCX files found in configured directories: {configured_dirs}")
            print("\nDone. Total chunks indexed: 0")
            return

        total_chunks = 0
        for file_path in files:
            file_path_str = str(file_path)
            print(f"\nProcessing: {file_path.name} ...")
            try:
                documents = ingestor.ingest(file_path_str)
                print(f"  Ingested {len(documents)} document sections")

                db_chunks = []
                for doc in documents:
                    doc_chunks = indexer.build_chunks(doc)
                    db_chunks.extend(doc_chunks)
                    print(f"    Prepared {len(doc_chunks)} chunks")

                replace_file_chunks(file_path_str, db_chunks)
                total_chunks += len(db_chunks)
                print(f"  Indexed {len(db_chunks)} chunks")
            except Exception as e:
                print(f"  FAILED: {e}")
                try:
                    replace_file_chunks(file_path_str, [])
                    print("  Removed previous chunks for failed file to avoid stale results")
                except Exception as cleanup_error:
                    print(f"  FAILED to remove previous chunks: {cleanup_error}")

        print(f"\nDone. Total chunks indexed: {total_chunks}")


if __name__ == "__main__":
    main()
