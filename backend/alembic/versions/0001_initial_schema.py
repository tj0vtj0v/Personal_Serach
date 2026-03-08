"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-03-08

"""
from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "files",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("path", sa.Text(), unique=True, nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("mtime", sa.Float(), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_files_path", "files", ["path"])

    op.create_table(
        "chunks",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "file_id",
            sa.Integer(),
            sa.ForeignKey("files.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("embedding_model_version", sa.String(255), nullable=False),
        sa.Column("vector_id", sa.String(255), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_chunks_file_id", "chunks", ["file_id"])
    op.create_index(
        "ix_chunks_embedding_model_version", "chunks", ["embedding_model_version"]
    )

    op.create_table(
        "index_runs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("status", sa.String(50), nullable=False, default="running"),
        sa.Column("stats", sa.JSON(), nullable=True),
    )


def downgrade():
    op.drop_table("index_runs")
    op.drop_table("chunks")
    op.drop_table("files")
