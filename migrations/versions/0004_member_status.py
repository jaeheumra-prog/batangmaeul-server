"""Seed status codes and store the current status on each team membership."""

from alembic import op
import sqlalchemy as sa


revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    types = op.create_table(
        "tblstatus_types",
        sa.Column("status_code", sa.String(16), primary_key=True),
        sa.Column("status_name", sa.String(32), nullable=False),
    )
    names = {"work": "작업 중", "read": "읽는 중", "meet": "회의 중", "rest": "휴식 중", "away": "자리 비움", "offline": "오프라인"}
    op.bulk_insert(types, [{"status_code": code, "status_name": name} for code, name in names.items()])
    op.add_column("tblmembers", sa.Column("status_code", sa.String(16)))
    op.create_foreign_key("fk_member_status", "tblmembers", "tblstatus_types", ["status_code"], ["status_code"])


def downgrade() -> None:
    op.drop_constraint("fk_member_status", "tblmembers", type_="foreignkey")
    op.drop_column("tblmembers", "status_code")
    op.drop_table("tblstatus_types")
