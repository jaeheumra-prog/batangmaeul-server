from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, ForeignKeyConstraint, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Schedule(Base):
    __tablename__ = "tblschedules"
    __table_args__ = (
        ForeignKeyConstraint(["team_id", "author_id"], ["tblmembers.team_id", "tblmembers.member_id"]),
        UniqueConstraint("author_id", "request_id", name="uq_schedule_request"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[int]
    author_id: Mapped[int]
    request_id: Mapped[UUID]
    kind: Mapped[str] = mapped_column(String(8))
    title: Mapped[str] = mapped_column(String(40))
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    duration_min: Mapped[int]


class Bulb(Base):
    __tablename__ = "tblbulbs"
    __table_args__ = (UniqueConstraint("team_id", "slot_start", name="uq_bulb_slot"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("tblteams.team_id"))
    slot_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    kind: Mapped[str] = mapped_column(String(8))
    member_count: Mapped[int]


class Together(Base):
    __tablename__ = "tbltogether"
    __table_args__ = (ForeignKeyConstraint(["team_id", "updated_by"], ["tblmembers.team_id", "tblmembers.member_id"]),)
    team_id: Mapped[int] = mapped_column(ForeignKey("tblteams.team_id"), primary_key=True)
    seconds: Mapped[float]
    meeting_seconds: Mapped[float]
    all_seconds: Mapped[float]
    max_members: Mapped[int]
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by: Mapped[int]
