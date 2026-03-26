"""Add user_id to swagger_sources for per-user API isolation.

Revision ID: 004
Revises: 003
Create Date: 2026-03-17
"""
from alembic import op
import sqlalchemy as sa

revision = "004"
down_revision = "003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "swagger_sources",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
    )
    op.create_index("ix_swagger_sources_user_id", "swagger_sources", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_swagger_sources_user_id", table_name="swagger_sources")
    op.drop_column("swagger_sources", "user_id")
