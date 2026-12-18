from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, AwareDatetime


class NewWork(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    request_id: UUID
    title: str = Field(min_length=1, max_length=80)
    assignee: int
    criteria: str = Field(default="", max_length=400)
    due: date | None = None
    starts_at: AwareDatetime | None = None
    room: bool = False


class WorkAction(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    action: Literal["start", "stop", "help", "review", "return", "done", "cancel", "note", "note_done", "note_cancel"]
    version: int
    log_id: int | None = None
    note: str = Field(default="", max_length=400)
    reviewer: int | None = None
    link: HttpUrl | None = Field(default=None, max_length=1000)
