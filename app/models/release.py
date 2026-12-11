from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class WindowsRelease(Base):
    __tablename__ = "windows_release"
    __table_args__ = (CheckConstraint("id = 1"),)
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    request_id: Mapped[int]
    status: Mapped[str] = mapped_column(String(16))
    source_commit: Mapped[str] = mapped_column(String(40))
    version: Mapped[str] = mapped_column(String(32))
    detail: Mapped[str] = mapped_column(String(160))
