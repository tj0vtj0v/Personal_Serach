"""face pipeline schema: persons and face_detections tables

Revision ID: 0004
Revises: 0003
Create Date: 2026-03-16
"""
from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "persons",
        sa.Column("id", sa.Integer(), nullable=False, autoincrement=True),
        sa.Column("name", sa.Text(), nullable=True),
        sa.Column("cover_vector_id", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "face_detections",
        sa.Column("id", sa.Integer(), nullable=False, autoincrement=True),
        sa.Column("file_id", sa.Integer(), nullable=False),
        sa.Column("person_id", sa.Integer(), nullable=True),
        sa.Column("vector_id", sa.String(255), nullable=False),
        sa.Column("bbox", sa.Text(), nullable=False),
        sa.Column("det_score", sa.Float(), nullable=False),
        sa.Column("confirmed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["file_id"], ["files.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["person_id"], ["persons.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("vector_id"),
    )

    op.create_index("ix_face_detections_file_id", "face_detections", ["file_id"])
    op.create_index("ix_face_detections_person_id", "face_detections", ["person_id"])


def downgrade():
    op.drop_index("ix_face_detections_person_id", table_name="face_detections")
    op.drop_index("ix_face_detections_file_id", table_name="face_detections")
    op.drop_table("face_detections")
    op.drop_table("persons")
