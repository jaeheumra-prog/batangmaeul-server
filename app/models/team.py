from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Team(Base):
    __tablename__ = "tblteams"

    team_id: Mapped[int] = mapped_column(primary_key=True)
    size: Mapped[int] = mapped_column(server_default="5")
    meeting_url: Mapped[str] = mapped_column(String(300), server_default="")
    team_name: Mapped[str] = mapped_column(String(50))
    owner_id: Mapped[int] = mapped_column(ForeignKey("tblusers.user_id"))
    invite_code_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Member(Base):
    __tablename__ = "tblmembers"
    __table_args__ = (
        UniqueConstraint("team_id", "slot", name="uq_member_slot"),
        UniqueConstraint("team_id", "user_id", name="uq_member_team_user"),
        UniqueConstraint("team_id", "member_id", name="uq_member_team_member"),
        CheckConstraint("elf_kind IN ('santa', 'stripe', 'hood')", name="ck_member_elf_kind"),
        CheckConstraint("house_kind IN ('red', 'log', 'mushroom', 'timber')", name="ck_member_house_kind"),
        CheckConstraint("elf_color BETWEEN 0 AND 7", name="ck_member_elf_color"),
    )

    member_id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("tblteams.team_id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("tblusers.user_id"), index=True)
    status_code: Mapped[str | None] = mapped_column(String(16), ForeignKey("tblstatus_types.status_code", name="fk_member_status"))
    slot: Mapped[int]
    focus_mode: Mapped[bool] = mapped_column(server_default="false")
    status_since: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    status_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_seen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    member_name: Mapped[str] = mapped_column(String(50))
    elf_kind: Mapped[str | None] = mapped_column(String(6))
    elf_color: Mapped[int | None]
    house_kind: Mapped[str | None] = mapped_column(String(8))
