"""add mime_type to files

Revision ID: 0003
Revises: 0002
Create Date: 2026-03-12
"""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("files", sa.Column("mime_type", sa.String(255), nullable=True))
    op.create_index("ix_files_mime_type", "files", ["mime_type"])


def downgrade():
    op.drop_index("ix_files_mime_type", table_name="files")
    op.drop_column("files", "mime_type")
