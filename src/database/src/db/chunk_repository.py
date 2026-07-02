from typing import Optional, Sequence

from sqlalchemy import select, delete
from sqlalchemy.orm import Session

from common.datatypes import DBChunk
from database.src.db.models import Chunk


class ChunkRepository:
    def __init__(self, session: Session):
        self.session = session

    def create(self, chunk: DBChunk) -> Chunk:
        db_chunk = Chunk(
            file_path=chunk.file_path,
            content=chunk.content,
            last_modified_at=chunk.last_modified_at,
            source_metadata=chunk.metadata or {},
            embedding=chunk.embedding,
        )

        self.session.add(db_chunk)
        self.session.commit()
        self.session.refresh(db_chunk)

        return db_chunk

    def create_many(self, chunks: Sequence[DBChunk]) -> list[Chunk]:
        db_chunks = [
            Chunk(
                file_path=chunk.file_path,
                content=chunk.content,
                last_modified_at=chunk.last_modified_at,
                source_metadata=chunk.metadata or {},
                embedding=chunk.embedding,
            )
            for chunk in chunks
        ]

        self.session.add_all(db_chunks)
        self.session.commit()

        for db_chunk in db_chunks:
            self.session.refresh(db_chunk)

        return db_chunks

    def replace_by_file_path(self, file_path: str, chunks: Sequence[DBChunk]) -> list[Chunk]:
        self.session.execute(delete(Chunk).where(Chunk.file_path == file_path))

        db_chunks = [
            Chunk(
                file_path=chunk.file_path,
                content=chunk.content,
                last_modified_at=chunk.last_modified_at,
                source_metadata=chunk.metadata or {},
                embedding=chunk.embedding,
            )
            for chunk in chunks
        ]

        self.session.add_all(db_chunks)
        self.session.commit()

        for db_chunk in db_chunks:
            self.session.refresh(db_chunk)

        return db_chunks

    def delete_except_file_paths(self, file_paths: Sequence[str]) -> int:
        statement = delete(Chunk)
        if file_paths:
            statement = statement.where(Chunk.file_path.not_in(file_paths))

        result = self.session.execute(statement)
        self.session.commit()

        return result.rowcount or 0

    def get_by_id(self, chunk_id: int) -> Optional[Chunk]:
        statement = select(Chunk).where(Chunk.id == chunk_id)
        return self.session.scalar(statement)

    def get_by_file_path(self, file_path: str) -> list[Chunk]:
        statement = (
            select(Chunk)
            .where(Chunk.file_path == file_path)
            .order_by(Chunk.id.asc())
        )

        return list(self.session.scalars(statement).all())

    def list_all(self, limit: int = 100, offset: int = 0) -> list[Chunk]:
        statement = (
            select(Chunk)
            .order_by(Chunk.id.asc())
            .limit(limit)
            .offset(offset)
        )

        return list(self.session.scalars(statement).all())

    def delete_by_file_path(self, file_path: str) -> int:
        statement = delete(Chunk).where(Chunk.file_path == file_path)

        result = self.session.execute(statement)
        self.session.commit()

        return result.rowcount or 0

    def update_embedding(self, chunk_id: int, embedding: list[float]) -> Optional[Chunk]:
        db_chunk = self.get_by_id(chunk_id)

        if db_chunk is None:
            return None

        db_chunk.embedding = embedding

        self.session.commit()
        self.session.refresh(db_chunk)

        return db_chunk

    def search_similar(
        self,
        embedding: list[float],
        limit: int = 10,
    ) -> list[Chunk]:
        statement = (
            select(Chunk)
            .where(Chunk.embedding.is_not(None))
            .order_by(Chunk.embedding.cosine_distance(embedding))
            .limit(limit)
        )

        return list(self.session.scalars(statement).all())

    def search_similar_with_scores(
        self,
        embedding: list[float],
        limit: int = 10,
    ) -> list[tuple[Chunk, float]]:
        distance = Chunk.embedding.cosine_distance(embedding)
        similarity = (1 - distance).label("similarity")
        statement = (
            select(Chunk, similarity)
            .where(Chunk.embedding.is_not(None))
            .order_by(distance)
            .limit(limit)
        )

        return [
            (chunk, float(score))
            for chunk, score in self.session.execute(statement).all()
        ]
