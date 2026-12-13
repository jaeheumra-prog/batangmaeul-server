"""Store each village member's selected elf appearance."""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tblmembers", sa.Column("elf_kind", sa.String(6), nullable=True))
    op.add_column("tblmembers", sa.Column("elf_color", sa.Integer(), nullable=True))
    op.create_check_constraint("ck_member_elf_kind", "tblmembers", "elf_kind IN ('santa', 'stripe', 'hood')")
    op.create_check_constraint("ck_member_elf_color", "tblmembers", "elf_color BETWEEN 0 AND 7")


def downgrade() -> None:
    op.drop_column("tblmembers", "elf_color")
    op.drop_column("tblmembers", "elf_kind")
