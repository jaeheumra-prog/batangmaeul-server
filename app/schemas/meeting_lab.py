from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator


class MeetingLink(BaseModel):
    meeting_url: str = Field(max_length=300)

    @field_validator("meeting_url")
    @classmethod
    def validate_https(cls, value):
        if value:
            url = HttpUrl(value)
            if url.scheme != "https" or url.username or url.password or any(c.isspace() for c in value):
                raise ValueError("HTTPS meeting link required")
        return value


class MeetingMemo(BaseModel):
    provider: Literal["gemini", "openai"] = "openai"
    notes: str = Field(min_length=1, max_length=6000)

    @field_validator("notes")
    @classmethod
    def nonblank(cls, text):
        if not text.strip():
            raise ValueError("Empty memo")
        return text.strip()


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: str
    decisions: list[str]
    action_items: list[str]
    notice_draft: str

    @field_validator("notice_draft")
    @classmethod
    def notice_fits(cls, text):
        if len(text) > 100:
            raise ValueError("Notice exceeds 100 characters")
        return text
