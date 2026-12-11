"""Persist the current admin-triggered Windows release request."""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    table = op.create_table(
        "windows_release",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=False),
        sa.Column("request_id", sa.Integer, nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("source_commit", sa.String(40), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("detail", sa.String(160), nullable=False),
        sa.CheckConstraint("id = 1"),
    )
    op.bulk_insert(table, [dict(id=1, request_id=0, status="idle", source_commit="", version="", detail="")])


def downgrade() -> None:
    op.drop_table("windows_release")
