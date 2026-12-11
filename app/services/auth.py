from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import security
from app.models import User


class UsernameTaken(Exception):
    pass


def register(db: Session, username: str, password: str) -> User:
    user = User(username=username, password_hash=security.hasher.hash(password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if exc.orig.sqlstate == "23505" and exc.orig.diag.constraint_name == "uq_tblusers_username_lower":
            raise UsernameTaken from exc
        raise
    return user


def authenticate(db: Session, username: str, password: str) -> User | None:
    user = db.scalar(select(User).where(func.lower(User.username) == func.lower(username)))
    digest = user.password_hash if user else security.dummy_hash
    valid = security.verify_password(digest, password)
    if valid and user and user.is_active:
        return user
    return None
