from datetime import datetime
from sqlalchemy import select, update, func, case, or_
from sqlalchemy.orm import Session, aliased

from app.models import Member, User
from app.schemas.status import MemberStatus, StatusCode, StatusSnapshot


def snapshot(db: Session, team_id: int, user_id: int) -> StatusSnapshot | None:
    viewer = aliased(Member)
    authorized = select(viewer.member_id).join(User, User.user_id == viewer.user_id).where(
        viewer.team_id == team_id, viewer.user_id == user_id, User.is_active,
    ).exists()
    query = select(Member).where(Member.team_id == team_id, authorized).order_by(Member.member_id)
    members = [MemberStatus.model_validate(row) for row in db.scalars(query)]
    if not members:
        return None
    return StatusSnapshot(team_id=team_id, members=members)


def set_status(db: Session, team_id: int, user_id: int, code: StatusCode, until: datetime | None = None) -> MemberStatus | None:
    statement = update(Member).where(Member.team_id == team_id, Member.user_id == user_id).values(
        status_since=case((or_(Member.status_code.is_distinct_from(code), Member.status_until.is_distinct_from(until)), func.now()), else_=Member.status_since),
        status_code=code, status_until=until, last_seen=func.now(),
    ).returning(Member)
    member = db.scalar(statement)
    if member is None:
        return None
    result = MemberStatus.model_validate(member)
    db.commit()
    return result
