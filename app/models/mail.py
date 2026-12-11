from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Index, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Mail(Base):
    __tablename__ = "tblmail"
    __table_args__ = (
        ForeignKeyConstraint(["team_id", "from_member_id"], ["tblmembers.team_id", "tblmembers.member_id"],
                             name="fk_mail_sender_team"),
        ForeignKeyConstraint(["team_id", "to_member_id"], ["tblmembers.team_id", "tblmembers.member_id"],
                             name="fk_mail_recipient_team"),
        CheckConstraint("mail_kind IN ('note', 'card')", name="ck_mail_kind"),
        UniqueConstraint("from_member_id", "client_request_id", name="uq_mail_sender_request"),
        Index("ix_mail_inbox", "to_member_id", "mail_id"),
        Index("ix_mail_sent", "from_member_id", "mail_id"),
    )

    mail_id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[int]
    from_member_id: Mapped[int]
    to_member_id: Mapped[int]
    client_request_id: Mapped[UUID]
    mail_kind: Mapped[str] = mapped_column(String(4))
    body_text: Mapped[str] = mapped_column(String(100))
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
