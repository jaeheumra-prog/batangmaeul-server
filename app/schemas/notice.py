from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CreateNotice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_request_id: UUID
    body_text: str = Field(min_length=1, max_length=100)

    @field_validator("body_text")
    @classmethod
    def valid_text(cls, value: str) -> str:
        if not value.strip() or "\x00" in value:
            raise ValueError("Notice must contain text and cannot contain NUL")
        value.encode("utf-8")
        return value


class NoticeInfo(BaseModel):
    notice_id: int
    team_id: int
    author_id: int
    body_text: str
    created_at: datetime
    check_count: int
    my_checked_at: datetime | None


class CheckInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    notice_id: int
    member_id: int
    checked_at: datetime
