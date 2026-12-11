from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SendMail(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_request_id: UUID
    to_member_id: int = Field(ge=1, le=2147483647)
    mail_kind: Literal["note", "card"]
    body_text: str = Field(min_length=1, max_length=100)

    @field_validator("body_text")
    @classmethod
    def valid_text(cls, value: str) -> str:
        if not value.strip() or "\x00" in value:
            raise ValueError("Message must contain text and cannot contain NUL")
        value.encode("utf-8")
        return value


class MailInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    mail_id: int
    team_id: int
    from_member_id: int
    to_member_id: int
    mail_kind: Literal["note", "card"]
    body_text: str
    sent_at: datetime
    read_at: datetime | None
