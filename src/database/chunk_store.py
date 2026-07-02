from database.src.db.database import get_session
from database.src.db.chunk_repository import ChunkRepository


def write_chunks(chunks):
    """Insert chunk records into the database.

    Args:
        chunks: Iterable of chunk objects to persist.
    """
    with get_session() as session:
        repo = ChunkRepository(session)

        for chunk in chunks:
            created = repo.create(chunk)
            print("Inserted ID:", created.id)


def replace_file_chunks(file_path: str, chunks):
    """Replace all chunks for a single source file."""
    with get_session() as session:
        repo = ChunkRepository(session)
        created_chunks = repo.replace_by_file_path(file_path, chunks)

    print(f"Replaced {len(created_chunks)} chunks for {file_path}")
    return created_chunks


def delete_chunks_not_in(file_paths: list[str]) -> int:
    """Delete chunks whose source file is no longer in the configured corpus."""
    with get_session() as session:
        repo = ChunkRepository(session)
        deleted_count = repo.delete_except_file_paths(file_paths)

    if deleted_count:
        print(f"Deleted {deleted_count} stale chunks")
    return deleted_count


def read_chunks(limit: int = 10000, offset: int = 0):
    """Read chunks from the database as a list of dictionaries.

    Args:
        limit: Maximum number of rows to return.
        offset: Number of rows to skip before reading.

    Returns:
        A list of table-like dictionaries for each chunk.
    """
    with get_session() as session:
        repo = ChunkRepository(session)
        chunks = repo.list_all(limit=limit, offset=offset)

    return [
        {
            "id": chunk.id,
            "file_path": chunk.file_path,
            "content": chunk.content,
            "last_modified_at": chunk.last_modified_at,
            "metadata": chunk.source_metadata or {},
            "embedding": chunk.embedding,
            "created_at": chunk.created_at,
            "updated_at": chunk.updated_at,
        }
        for chunk in chunks
    ]


def search_similar_chunks(embedding: list[float], limit: int = 50):
    """Search chunks by pgvector cosine similarity in the database."""
    with get_session() as session:
        repo = ChunkRepository(session)
        results = repo.search_similar_with_scores(embedding, limit=limit)

    return [
        (
            {
                "id": chunk.id,
                "file_path": chunk.file_path,
                "content": chunk.content,
                "last_modified_at": chunk.last_modified_at,
                "metadata": chunk.source_metadata or {},
                "embedding": chunk.embedding,
                "created_at": chunk.created_at,
                "updated_at": chunk.updated_at,
            },
            score,
        )
        for chunk, score in results
    ]
