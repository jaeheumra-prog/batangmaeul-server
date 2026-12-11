from fastapi import APIRouter, HTTPException, Response

from app.core.security import issue_token
from app.dependencies import CurrentUser, Database
from app.schemas.auth import AccessToken, AuthError, LoginBody, RegisterBody, UserInfo
from app.services import auth


router = APIRouter(prefix="/api/v1", tags=["Authentication"])


@router.post(
    "/auth/register", response_model=UserInfo, status_code=201,
    responses={409: {"model": AuthError, "description": "username_taken"}},
)
def register(body: RegisterBody, db: Database):
    try:
        return auth.register(db, body.username, body.password.get_secret_value())
    except auth.UsernameTaken:
        raise HTTPException(409, detail="username_taken") from None


@router.post(
    "/auth/login", response_model=AccessToken,
    responses={401: {"model": AuthError, "description": "invalid_credentials"}},
)
def login(body: LoginBody, db: Database, response: Response):
    user = auth.authenticate(db, body.username, body.password.get_secret_value())
    if user is None:
        raise HTTPException(401, detail="invalid_credentials", headers={"WWW-Authenticate": "Bearer"})
    token, lifetime = issue_token(user.user_id)
    response.headers["Cache-Control"] = "no-store"
    return AccessToken(access_token=token, expires_in=lifetime)


@router.get(
    "/users/me", response_model=UserInfo,
    responses={401: {"model": AuthError, "description": "invalid_token"}},
)
def me(user: CurrentUser):
    return user


@router.get("/admin/me", response_model=UserInfo, responses={403: {"model": AuthError}})
def admin_me(user: CurrentUser):
    if not user.is_admin:
        raise HTTPException(403, detail="admin_required")
    return user
