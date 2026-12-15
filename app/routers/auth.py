import jwt
from fastapi import APIRouter, HTTPException, Response

from app.core.security import REFRESH_AUDIENCE, issue_refresh_token, issue_token, token_user_id
from app.dependencies import AdminUser, CurrentUser, Database
from app.models import User
from app.schemas.auth import AccessToken, AuthError, RefreshBody, RegisterBody, SessionLogin, UserInfo
from app.services import auth


router = APIRouter(prefix="/api/v1", tags=["Authentication"])


@router.post(
    "/auth/register", response_model=UserInfo, status_code=201,
    responses={400: {"model": AuthError, "description": "username_too_long"}, 409: {"model": AuthError, "description": "username_taken"}},
)
def register(body: RegisterBody, db: Database):
    try:
        return auth.register(db, body.username, body.password.get_secret_value())
    except auth.UsernameTaken:
        raise HTTPException(409, detail="username_taken") from None


@router.post(
    "/auth/login", response_model=AccessToken, response_model_exclude_none=True,
    responses={401: {"model": AuthError, "description": "invalid_credentials"}},
)
def login(body: SessionLogin, db: Database, response: Response):
    user = auth.authenticate(db, body.username, body.password.get_secret_value())
    if user is None:
        raise HTTPException(401, detail="invalid_credentials", headers={"WWW-Authenticate": "Bearer"})
    return session_response(user, response, renewable=body.renewable)


def session_response(user: User, response: Response, *, renewable: bool = False):
    token, lifetime = issue_token(user.user_id)
    response.headers["Cache-Control"] = "no-store"
    return AccessToken(access_token=token, expires_in=lifetime, is_admin=user.is_admin,
                       refresh_token=issue_refresh_token(user.user_id) if renewable else None)


@router.post("/auth/refresh", response_model=AccessToken, response_model_exclude_none=True)
def refresh(body: RefreshBody, db: Database, response: Response):
    unauthorized = HTTPException(401, detail="invalid_session")
    try:
        user_id = token_user_id(body.refresh_token.get_secret_value(), audience=REFRESH_AUDIENCE)
    except jwt.InvalidTokenError:
        raise unauthorized from None
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise unauthorized
    return session_response(user, response)


@router.get(
    "/users/me", response_model=UserInfo,
    responses={401: {"model": AuthError, "description": "invalid_token"}},
)
def me(user: CurrentUser):
    return user


@router.get("/admin/me", response_model=UserInfo, responses={403: {"model": AuthError}})
def admin_me(user: AdminUser):
    return user
