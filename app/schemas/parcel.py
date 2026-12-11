from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ParcelInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    parcel_id: int
    team_id: int
    from_member_id: int
    to_member_id: int
    file_name: str
    file_size: int
    sha256: str
    sent_at: datetime
    expires_at: datetime
    opened_at: datetime | None
