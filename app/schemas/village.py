from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)


class Focus(Input):
    on: bool


class MemberLook(Input):
    house_kind: Literal["red", "log", "mushroom", "timber"] | None = None
    elf_kind: Literal["santa", "stripe", "hood"]
    elf_color: int = Field(strict=True, ge=0, le=7)


class ScheduleEdit(Input):
    title: str = Field(min_length=1, max_length=40)
    start_at: AwareDatetime
    duration_min: int = Field(ge=0, le=32767)

    def valid_for(self, kind: str) -> bool:
        return (kind == "deadline") == (self.duration_min == 0)


class ScheduleInput(ScheduleEdit):
    request_id: UUID
    kind: Literal["deadline", "meeting"]

    @model_validator(mode="after")
    def validate_duration(self):
        if not self.valid_for(self.kind):
            raise ValueError("마감은 0분, 회의는 1분 이상이어야 합니다")
        return self


class Progress(Input):
    seconds: float = Field(ge=0, lt=1800)
    meeting_seconds: float = Field(ge=0)
    all_seconds: float = Field(ge=0)
    max_members: int = Field(ge=0, le=6)
    started_at: AwareDatetime | None

    @model_validator(mode="after")
    def validate_seconds(self):
        if max(self.meeting_seconds, self.all_seconds) > self.seconds:
            raise ValueError("부분 시간은 함께한 시간을 초과할 수 없습니다")
        return self


class BulbInput(Input):
    slot_start: AwareDatetime
    kind: Literal["normal", "meeting", "star"]
    member_count: int = Field(ge=2, le=6)
