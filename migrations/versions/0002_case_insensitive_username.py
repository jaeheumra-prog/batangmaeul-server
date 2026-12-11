"""Enforce unique usernames using the same PostgreSQL lower() as login."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # A collision aborts the transaction and preserves both existing accounts.
    op.create_index("uq_tblusers_username_lower", "tblusers", [sa.text("lower(username)")], unique=True)
    op.drop_constraint("tblusers_username_key", "tblusers", type_="unique")


def downgrade() -> None:
    op.create_unique_constraint("tblusers_username_key", "tblusers", ["username"])
    op.drop_index("uq_tblusers_username_lower", table_name="tblusers")
