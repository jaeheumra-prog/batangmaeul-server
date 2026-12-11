from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class StatusType(Base):
    __tablename__ = "tblstatus_types"

    status_code: Mapped[str] = mapped_column(String(16), primary_key=True)
    status_name: Mapped[str] = mapped_column(String(32))
