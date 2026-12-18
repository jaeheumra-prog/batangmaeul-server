from datetime import date
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class NewTodo(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    request_id: UUID
    day: date
    title: str = Field(min_length=1, max_length=120)


class CheckTodo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)
    done: bool


class WriteMemo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1)
    memo: str = Field(max_length=1000)


class TodoView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    day: date
    title: str
    done: bool
    memo: str
    version: int
