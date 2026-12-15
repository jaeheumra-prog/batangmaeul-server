from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, HttpUrl, StringConstraints, field_validator


def printable(value: str) -> str:
    if not value.isprintable():
        raise ValueError("Control characters are not allowed")
    return value


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50), AfterValidator(printable)]


class MeetingLink(BaseModel):
    model_config = ConfigDict(extra="forbid")
    meeting_url: str = Field(max_length=300)

    @field_validator("meeting_url")
    @classmethod
    def valid_url(cls, value: str) -> str:
        if value:
            if not value.lower().startswith(("http://", "https://")) or any(c.isspace() for c in value) or not value.isprintable():
                raise ValueError("Expected an HTTP or HTTPS URL")
            HttpUrl(value)
        return value


class TeamCreate(BaseModel):
    size: int = Field(default=5, ge=2, le=6)
    meeting_url: str = Field(default="", max_length=300, pattern=r"^(https://[^\s]+)?$")
    model_config = ConfigDict(extra="forbid")
    team_name: Name
    member_name: Name | None = None


class TeamJoin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    invite_code: str = Field(pattern=r"^[a-zA-Z0-9_-]{24}$")
    member_name: Name | None = None


class TeamInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    team_id: int
    team_name: str


class InviteInfo(BaseModel):
    invite_code: str


class TeamCreated(TeamInfo, InviteInfo):
    pass


class MemberInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    member_id: int
    member_name: str


class MyTeam(TeamInfo):
    my_member_id: int
    is_owner: bool
