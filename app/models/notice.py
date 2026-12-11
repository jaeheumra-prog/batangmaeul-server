from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKeyConstraint, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Notice(Base):
    __tablename__ = "tblnotices"
    __table_args__ = (
        ForeignKeyConstraint(["team_id", "author_id"], ["tblmembers.team_id", "tblmembers.member_id"],
                             name="fk_notice_author_team"),
        UniqueConstraint("team_id", "notice_id", name="uq_notice_team_notice"),
        UniqueConstraint("author_id", "client_request_id", name="uq_notice_author_request"),
    )

    notice_id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[int]
    author_id: Mapped[int]
    client_request_id: Mapped[UUID]
    body_text: Mapped[str] = mapped_column(String(2000))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class NoticeCheck(Base):
    __tablename__ = "tblnotice_checks"
    __table_args__ = (
        ForeignKeyConstraint(["team_id", "notice_id"], ["tblnotices.team_id", "tblnotices.notice_id"],
                             name="fk_notice_check_notice_team"),
        ForeignKeyConstraint(["team_id", "member_id"], ["tblmembers.team_id", "tblmembers.member_id"],
                             name="fk_notice_check_member_team"),
        UniqueConstraint("notice_id", "member_id", name="uq_notice_check_member"),
    )

    notice_check_id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[int]
    notice_id: Mapped[int]
    member_id: Mapped[int]
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
