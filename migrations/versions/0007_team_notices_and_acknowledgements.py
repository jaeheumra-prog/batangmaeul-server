"""Team notices and one acknowledgement per member."""

from alembic import op
import sqlalchemy as sa


revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('tblnotices',
        sa.Column('notice_id', sa.Integer(), nullable=False),
        sa.Column('team_id', sa.Integer(), nullable=False),
        sa.Column('author_id', sa.Integer(), nullable=False),
        sa.Column('client_request_id', sa.Uuid(), nullable=False),
        sa.Column('body_text', sa.String(length=2000), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['team_id', 'author_id'], ['tblmembers.team_id', 'tblmembers.member_id'], name='fk_notice_author_team'),
        sa.PrimaryKeyConstraint('notice_id'),
        sa.UniqueConstraint('author_id', 'client_request_id', name='uq_notice_author_request'),
        sa.UniqueConstraint('team_id', 'notice_id', name='uq_notice_team_notice')
    )
    op.create_table('tblnotice_checks',
        sa.Column('notice_check_id', sa.Integer(), nullable=False),
        sa.Column('team_id', sa.Integer(), nullable=False),
        sa.Column('notice_id', sa.Integer(), nullable=False),
        sa.Column('member_id', sa.Integer(), nullable=False),
        sa.Column('checked_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['team_id', 'member_id'], ['tblmembers.team_id', 'tblmembers.member_id'], name='fk_notice_check_member_team'),
        sa.ForeignKeyConstraint(['team_id', 'notice_id'], ['tblnotices.team_id', 'tblnotices.notice_id'], name='fk_notice_check_notice_team'),
        sa.PrimaryKeyConstraint('notice_check_id'),
        sa.UniqueConstraint('notice_id', 'member_id', name='uq_notice_check_member')
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('tblnotice_checks')
    op.drop_table('tblnotices')
