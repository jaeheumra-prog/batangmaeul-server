from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.config import settings


hasher = PasswordHasher()
dummy_hash = hasher.hash(token_urlsafe(32))
ISSUER = "elf-village"
REFRESH_AUDIENCE = "elf-village-session-renewal"


def verify_password(digest: str, password: str) -> bool:
    try:
        return hasher.verify(digest, password)
    except VerifyMismatchError:
        return False


def issue_token(user_id: int) -> tuple[str, int]:
    now = datetime.now(timezone.utc)
    lifetime = timedelta(minutes=settings.access_token_minutes)
    claims = {"sub": str(user_id), "iss": ISSUER, "iat": now, "exp": now + lifetime}
    token = jwt.encode(claims, settings.jwt_secret.get_secret_value(), algorithm="HS256")
    return token, int(lifetime.total_seconds())


def issue_refresh_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    claims = {"sub": str(user_id), "iss": ISSUER, "aud": REFRESH_AUDIENCE,
              "iat": now, "exp": now + timedelta(days=7), "jti": token_urlsafe(24)}
    return jwt.encode(claims, settings.jwt_secret.get_secret_value(), algorithm="HS256")


def token_user_id(token: str, *, audience: str | None = None) -> int:
    claims = jwt.decode(
        token, settings.jwt_secret.get_secret_value(), algorithms=["HS256"], issuer=ISSUER,
        audience=audience, options={"require": ["sub", "iss", "iat", "exp"]},
    )
    subject = claims["sub"]
    if not isinstance(subject, str) or not subject.isascii() or not subject.isdecimal() or len(subject) > 10:
        raise jwt.InvalidTokenError("Invalid subject")
    user_id = int(subject)
    if not 1 <= user_id <= 2147483647:
        raise jwt.InvalidTokenError("Invalid subject")
    return user_id
