"""Account-private daily checklists."""
from alembic import op
import sqlalchemy as sa

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("personal_todos",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("owner_id", sa.Integer, sa.ForeignKey("tblusers.user_id"), nullable=False),
        sa.Column("request_id", sa.Uuid, nullable=False),
        sa.Column("day", sa.Date, nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("memo", sa.String(1000), nullable=False, server_default=""),
        sa.Column("done", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.UniqueConstraint("owner_id", "request_id"))
    op.create_index("ix_personal_todos_owner_day", "personal_todos", ["owner_id", "day"])


def downgrade():
    op.drop_table("personal_todos")
