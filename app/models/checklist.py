from datetime import date
from uuid import UUID

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class PersonalTodo(Base):
    __tablename__ = "personal_todos"
    __table_args__ = (
        UniqueConstraint("owner_id", "request_id"),
        Index("ix_personal_todos_owner_day", "owner_id", "day"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("tblusers.user_id"))
    request_id: Mapped[UUID]
    day: Mapped[date]
    title: Mapped[str] = mapped_column(String(120))
    memo: Mapped[str] = mapped_column(String(1000), server_default="")
    done: Mapped[bool] = mapped_column(server_default=false())
    version: Mapped[int] = mapped_column(server_default="1")
