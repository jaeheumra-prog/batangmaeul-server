from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Path
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import token_user_id
from app.database import get_db
from app.models import Member, User


Database = Annotated[Session, Depends(get_db)]
Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]


def current_user(credentials: Bearer, db: Database):
    unauthorized = HTTPException(401, detail="invalid_token", headers={"WWW-Authenticate": "Bearer"})
    if credentials is None:
        raise unauthorized
    try:
        user_id = token_user_id(credentials.credentials)
    except jwt.InvalidTokenError:
        raise unauthorized from None
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_admin(user: CurrentUser) -> User:
    if not user.is_admin:
        raise HTTPException(403, detail="admin_required")
    return user


AdminUser = Annotated[User, Depends(require_admin)]

TeamId = Annotated[int, Path(ge=1, le=2147483647)]


def current_member(team_id: TeamId, user: CurrentUser, db: Database) -> Member:
    member = db.scalar(select(Member).where(Member.team_id == team_id, Member.user_id == user.user_id))
    if member is None:
        raise HTTPException(404, detail="team_not_found")
    return member


MyMember = Annotated[Member, Depends(current_member)]
