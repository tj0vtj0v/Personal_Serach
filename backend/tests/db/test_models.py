from sqlalchemy import inspect as sa_inspect
from app.db.models import File, Chunk, IndexRun
import datetime


def test_files_table_schema(db_engine):
    inspector = sa_inspect(db_engine)
    cols = {c["name"]: c for c in inspector.get_columns("files")}
    assert "id" in cols
    assert "path" in cols
    assert "content_hash" in cols
    assert "mtime" in cols
    assert "size" in cols
    assert "created_at" in cols
    assert "updated_at" in cols
    # SQLite reports unique=True columns as unique indexes, not as unique constraints.
    # We check both to be safe and dialect-agnostic.
    unique_constraints = inspector.get_unique_constraints("files")
    unique_cols_from_constraints = [col for uc in unique_constraints for col in uc["column_names"]]
    unique_indexes = [idx for idx in inspector.get_indexes("files") if idx.get("unique")]
    unique_cols_from_indexes = [col for idx in unique_indexes for col in idx["column_names"]]
    unique_cols = set(unique_cols_from_constraints) | set(unique_cols_from_indexes)
    assert "path" in unique_cols


def test_chunks_table_schema(db_engine):
    inspector = sa_inspect(db_engine)
    cols = {c["name"] for c in inspector.get_columns("chunks")}
    assert {"id", "file_id", "embedding_model_version", "vector_id", "chunk_index", "created_at"}.issubset(cols)


def test_index_runs_table_schema(db_engine):
    inspector = sa_inspect(db_engine)
    cols = {c["name"]: c for c in inspector.get_columns("index_runs")}
    assert {"id", "started_at", "finished_at", "status", "stats"}.issubset(set(cols.keys()))
    assert cols["finished_at"]["nullable"] is True
    assert cols["stats"]["nullable"] is True


def test_cascade_delete(db_session):
    file = File(path="/a/b.txt", content_hash="abc123", mtime=1.0, size=100)
    db_session.add(file)
    db_session.flush()
    db_session.add_all([
        Chunk(file_id=file.id, embedding_model_version="nomic-embed-text", vector_id="v1", chunk_index=0),
        Chunk(file_id=file.id, embedding_model_version="nomic-embed-text", vector_id="v2", chunk_index=1),
    ])
    db_session.commit()
    db_session.delete(file)
    db_session.commit()
    assert db_session.query(Chunk).count() == 0
