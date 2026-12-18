from datetime import date, datetime
from uuid import UUID

from sqlalchemy import Date, DateTime, ForeignKey, Index, String, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class WorkItem(Base):
    __tablename__ = "work_items"
    __table_args__ = (UniqueConstraint("creator", "request_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("tblteams.team_id"), index=True)
    creator: Mapped[int] = mapped_column(ForeignKey("tblmembers.member_id"))
    request_id: Mapped[UUID]
    assignee: Mapped[int] = mapped_column(ForeignKey("tblmembers.member_id"))
    reviewer: Mapped[int | None] = mapped_column(ForeignKey("tblmembers.member_id"))
    title: Mapped[str] = mapped_column(String(80))
    criteria: Mapped[str] = mapped_column(String(400))
    due: Mapped[date | None] = mapped_column(Date)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    room: Mapped[bool]
    phase: Mapped[str] = mapped_column(String(12))
    help: Mapped[str] = mapped_column(String(180))
    link: Mapped[str] = mapped_column(String(1000))
    version: Mapped[int]


class WorkSession(Base):
    __tablename__ = "work_sessions"
    __table_args__ = (Index("uq_work_session_open", "member_id", unique=True, postgresql_where=text("ended IS NULL")),)
    id: Mapped[int] = mapped_column(primary_key=True)
    task: Mapped[int] = mapped_column(ForeignKey("work_items.id"), index=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("tblmembers.member_id"), index=True)
    started: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class WorkLog(Base):
    __tablename__ = "work_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    task: Mapped[int] = mapped_column(ForeignKey("work_items.id"), index=True)
    author: Mapped[int] = mapped_column(ForeignKey("tblmembers.member_id"))
    note: Mapped[str] = mapped_column(String(650))
    note_state: Mapped[str | None] = mapped_column(String(12))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Attendance(Base):
    __tablename__ = "work_attendance"
    member_id: Mapped[int] = mapped_column(ForeignKey("tblmembers.member_id"), primary_key=True)
    day: Mapped[date] = mapped_column(primary_key=True)
