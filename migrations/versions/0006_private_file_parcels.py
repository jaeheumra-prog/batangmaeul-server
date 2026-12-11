"""Private file parcels with team-scoped participants and expiration."""
from alembic import op
import sqlalchemy as sa


revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('tblparcels',
        sa.Column('parcel_id', sa.Integer(), nullable=False),
        sa.Column('team_id', sa.Integer(), nullable=False),
        sa.Column('from_member_id', sa.Integer(), nullable=False),
        sa.Column('to_member_id', sa.Integer(), nullable=False),
        sa.Column('request_id', sa.Uuid(), nullable=False),
        sa.Column('storage_key', sa.Uuid(), nullable=False),
        sa.Column('file_name', sa.String(length=180), nullable=False),
        sa.Column('file_size', sa.BigInteger(), nullable=True),
        sa.Column('sha256', sa.String(length=64), nullable=True),
        sa.Column('sent_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('opened_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('file_size BETWEEN 0 AND 50000000', name='ck_parcel_size'),
        sa.ForeignKeyConstraint(['team_id', 'from_member_id'], ['tblmembers.team_id', 'tblmembers.member_id'], name='fk_parcel_sender_team'),
        sa.ForeignKeyConstraint(['team_id', 'to_member_id'], ['tblmembers.team_id', 'tblmembers.member_id'], name='fk_parcel_recipient_team'),
        sa.PrimaryKeyConstraint('parcel_id'),
        sa.UniqueConstraint('from_member_id', 'request_id', name='uq_parcel_request'),
        sa.UniqueConstraint('storage_key')
    )
    op.create_index('ix_parcel_expiry', 'tblparcels', ['expires_at'], unique=False)
    op.create_index('ix_parcel_inbox', 'tblparcels', ['to_member_id', 'parcel_id'], unique=False)
    op.create_index('ix_parcel_sent', 'tblparcels', ['from_member_id', 'parcel_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_parcel_sent', table_name='tblparcels')
    op.drop_index('ix_parcel_inbox', table_name='tblparcels')
    op.drop_index('ix_parcel_expiry', table_name='tblparcels')
    op.drop_table('tblparcels')
