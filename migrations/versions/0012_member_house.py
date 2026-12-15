"""Persist the selected house for each team membership."""
import sqlalchemy as sa
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tblmembers", sa.Column("house_kind", sa.String(8), nullable=True))
    op.create_check_constraint("ck_member_house_kind", "tblmembers", "house_kind IN ('red', 'log', 'mushroom', 'timber')")


def downgrade() -> None:
    op.drop_column("tblmembers", "house_kind")
