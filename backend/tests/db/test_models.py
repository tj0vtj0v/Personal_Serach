from sqlalchemy import inspect as sa_inspect
from app.db.models import File, Chunk, IndexRun, User, Group, UserGroup, Source, SourceGrant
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


def test_users_table_schema(db_engine):
    inspector = sa_inspect(db_engine)
    cols = {c["name"] for c in inspector.get_columns("users")}
    assert {"id", "username", "hashed_password", "is_admin", "is_active", "created_at"}.issubset(cols)


def test_groups_table_schema(db_engine):
    inspector = sa_inspect(db_engine)
    cols = {c["name"] for c in inspector.get_columns("groups")}
    assert {"id", "name", "created_at"}.issubset(cols)


def test_user_groups_table_schema(db_engine):
    inspector = sa_inspect(db_engine)
    cols = {c["name"] for c in inspector.get_columns("user_groups")}
    assert {"user_id", "group_id"}.issubset(cols)


def test_sources_table_schema(db_engine):
    inspector = sa_inspect(db_engine)
    cols = {c["name"] for c in inspector.get_columns("sources")}
    assert {"id", "path", "source_type", "hostname", "is_public", "created_at"}.issubset(cols)


def test_source_grants_table_schema(db_engine):
    inspector = sa_inspect(db_engine)
    cols = {c["name"] for c in inspector.get_columns("source_grants")}
    assert {"id", "source_id", "user_id", "group_id"}.issubset(cols)


def test_files_source_id_column(db_engine):
    inspector = sa_inspect(db_engine)
    cols = {c["name"] for c in inspector.get_columns("files")}
    assert "source_id" in cols


def test_files_mime_type_column(db_engine):
    """Files table must have a nullable mime_type column (added in migration 0003)."""
    inspector = sa_inspect(db_engine)
    cols = {c["name"]: c for c in inspector.get_columns("files")}
    assert "mime_type" in cols, "files.mime_type column must exist (migration 0003)"
    assert cols["mime_type"]["nullable"] is True, "files.mime_type must be nullable"


def test_user_cascade_deletes_user_groups(db_session):
    user = User(username="alice", hashed_password="hashed", is_admin=False, is_active=True)
    group = Group(name="engineers")
    db_session.add_all([user, group])
    db_session.flush()
    ug = UserGroup(user_id=user.id, group_id=group.id)
    db_session.add(ug)
    db_session.commit()
    assert db_session.query(UserGroup).count() == 1
    db_session.delete(user)
    db_session.commit()
    assert db_session.query(UserGroup).count() == 0


def test_source_grant_cascade(db_session):
    source = Source(path="/mnt/data", source_type="local", is_public=False)
    user = User(username="bob", hashed_password="hashed", is_admin=False, is_active=True)
    db_session.add_all([source, user])
    db_session.flush()
    grant = SourceGrant(source_id=source.id, user_id=user.id)
    db_session.add(grant)
    db_session.commit()
    assert db_session.query(SourceGrant).count() == 1
    db_session.delete(source)
    db_session.commit()
    assert db_session.query(SourceGrant).count() == 0
