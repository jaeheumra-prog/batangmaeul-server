from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKeyConstraint, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Parcel(Base):
    __tablename__ = "tblparcels"
    __table_args__ = (
        ForeignKeyConstraint(["team_id", "from_member_id"], ["tblmembers.team_id", "tblmembers.member_id"],
                             name="fk_parcel_sender_team"),
        ForeignKeyConstraint(["team_id", "to_member_id"], ["tblmembers.team_id", "tblmembers.member_id"],
                             name="fk_parcel_recipient_team"),
        UniqueConstraint("from_member_id", "request_id", name="uq_parcel_request"),
        CheckConstraint("file_size BETWEEN 0 AND 52428800", name="ck_parcel_size"),
        Index("ix_parcel_expiry", "expires_at"),
        Index("ix_parcel_inbox", "to_member_id", "parcel_id"),
        Index("ix_parcel_sent", "from_member_id", "parcel_id"),
    )

    parcel_id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[int]
    from_member_id: Mapped[int]
    to_member_id: Mapped[int]
    request_id: Mapped[UUID]
    storage_key: Mapped[UUID] = mapped_column(unique=True)
    file_name: Mapped[str] = mapped_column(String(180))
    file_size: Mapped[int | None] = mapped_column(BigInteger)
    sha256: Mapped[str | None] = mapped_column(String(64))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
