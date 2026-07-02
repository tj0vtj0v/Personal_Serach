"""add chunk metadata

Revision ID: 0002_add_chunk_metadata
Revises: 0001_create_chunks_table
Create Date: 2026-06-28
"""

from typing import Sequence, Union

from alembic import op

revision: str = "0002_add_chunk_metadata"
down_revision: Union[str, None] = "0001_create_chunks_table"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE chunks ADD COLUMN IF NOT EXISTS metadata JSONB NOT NULL DEFAULT '{}'::jsonb")


def downgrade() -> None:
    op.execute("ALTER TABLE chunks DROP COLUMN IF EXISTS metadata")
