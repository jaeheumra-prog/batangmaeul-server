from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict


StatusCode = Literal["work", "read", "meet", "rest", "away", "offline"]


class StatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status_code: StatusCode
    status_until: AwareDatetime | None = None


class MemberStatus(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    member_id: int
    member_name: str
    status_code: StatusCode | None


class StatusSnapshot(BaseModel):
    type: Literal["status.snapshot"] = "status.snapshot"
    team_id: int
    members: list[MemberStatus]
