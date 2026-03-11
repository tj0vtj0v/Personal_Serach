"""schema and auth foundation

Revision ID: 0002
Revises: 0001
Create Date: 2026-03-11
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("username", sa.String(255), unique=True, nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("is_admin", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_users_username", "users", ["username"])

    op.create_table(
        "groups",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(255), unique=True, nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_groups_name", "groups", ["name"])

    op.create_table(
        "user_groups",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("group_id", sa.Integer(), sa.ForeignKey("groups.id", ondelete="CASCADE"), nullable=False),
        sa.PrimaryKeyConstraint("user_id", "group_id"),
    )

    op.create_table(
        "sources",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("path", sa.Text(), unique=True, nullable=False),
        sa.Column("source_type", sa.String(50), nullable=False, server_default="local"),
        sa.Column("hostname", sa.String(255), nullable=True),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_sources_path", "sources", ["path"])

    op.create_table(
        "source_grants",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("source_id", sa.Integer(), sa.ForeignKey("sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
        sa.Column("group_id", sa.Integer(), sa.ForeignKey("groups.id", ondelete="CASCADE"), nullable=True),
    )

    # Extend existing files table — must use batch mode for SQLite ALTER TABLE
    with op.batch_alter_table("files") as batch_op:
        batch_op.add_column(sa.Column("source_id", sa.Integer(), sa.ForeignKey("sources.id"), nullable=True))
        batch_op.create_index("ix_files_source_id", ["source_id"])


def downgrade():
    with op.batch_alter_table("files") as batch_op:
        batch_op.drop_index("ix_files_source_id")
        batch_op.drop_column("source_id")
    op.drop_table("source_grants")
    op.drop_table("sources")
    op.drop_table("user_groups")
    op.drop_table("groups")
    op.drop_index("ix_users_username", "users")
    op.drop_table("users")
