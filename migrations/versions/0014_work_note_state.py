"""Track the state of user-written work notes."""
from alembic import op
import sqlalchemy as sa

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("work_logs", sa.Column("note_state", sa.String(12), nullable=True))
    op.execute("UPDATE work_logs SET note_state = 'open' WHERE note LIKE '작업 기록 · %'")


def downgrade():
    op.drop_column("work_logs", "note_state")
