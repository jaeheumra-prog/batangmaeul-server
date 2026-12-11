from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator


class LoginBody(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: SecretStr = Field(min_length=1)

    @field_validator("username")
    @classmethod
    def valid_username(cls, value: str) -> str:
        if not value.isprintable() or any(char.isspace() for char in value):
            raise ValueError("Whitespace and control characters are not allowed")
        return value

    @field_validator("password")
    @classmethod
    def valid_encoding(cls, value: SecretStr) -> SecretStr:
        value.get_secret_value().encode("utf-8")
        return value


class RegisterBody(LoginBody):
    pass


class SessionLogin(LoginBody):
    renewable: bool = False


class RefreshBody(BaseModel):
    refresh_token: SecretStr = Field(min_length=1, max_length=2048)


class UserInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    user_id: int
    username: str
    created_at: datetime


class AccessToken(BaseModel):
    is_admin: bool
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    refresh_token: str | None = None


class AuthError(BaseModel):
    detail: str
