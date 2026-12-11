"""Keep both mail participants within the same team."""

from alembic import op
import sqlalchemy as sa


revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_unique_constraint("uq_member_team_member", "tblmembers", ["team_id", "member_id"])
    op.create_table('tblmail',
        sa.Column('mail_id', sa.Integer(), nullable=False),
        sa.Column('team_id', sa.Integer(), nullable=False),
        sa.Column('from_member_id', sa.Integer(), nullable=False),
        sa.Column('to_member_id', sa.Integer(), nullable=False),
        sa.Column('client_request_id', sa.Uuid(), nullable=False),
        sa.Column('mail_kind', sa.String(length=4), nullable=False),
        sa.Column('body_text', sa.String(length=100), nullable=False),
        sa.Column('sent_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("mail_kind IN ('note', 'card')", name='ck_mail_kind'),
        sa.ForeignKeyConstraint(['team_id', 'from_member_id'], ['tblmembers.team_id', 'tblmembers.member_id'], name='fk_mail_sender_team'),
        sa.ForeignKeyConstraint(['team_id', 'to_member_id'], ['tblmembers.team_id', 'tblmembers.member_id'], name='fk_mail_recipient_team'),
        sa.PrimaryKeyConstraint('mail_id'),
        sa.UniqueConstraint('from_member_id', 'client_request_id', name='uq_mail_sender_request')
    )
    op.create_index('ix_mail_inbox', 'tblmail', ['to_member_id', 'mail_id'], unique=False)
    op.create_index('ix_mail_sent', 'tblmail', ['from_member_id', 'mail_id'], unique=False)


def downgrade() -> None:
    op.drop_table("tblmail")
    op.drop_constraint("uq_member_team_member", "tblmembers", type_="unique")
