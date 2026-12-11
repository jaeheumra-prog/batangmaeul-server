import hashlib
import secrets

from fastapi import HTTPException
from sqlalchemy import select, func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Member, Team, User
from app.schemas.team import InviteInfo


def digest(code: str) -> str:
    return hashlib.sha256(code.encode("ascii")).hexdigest()


def new_invite(team: Team) -> InviteInfo:
    code = secrets.token_urlsafe(18)
    team.invite_code_hash = digest(code)
    return InviteInfo(invite_code=code)


def create(db: Session, user: User, team_name: str, member_name: str | None, size: int = 5, meeting_url: str = ""):
    team = Team(size=size, meeting_url=meeting_url, team_name=team_name, owner_id=user.user_id)
    invite = new_invite(team)
    db.add(team)
    db.flush()
    db.add(Member(slot=0, last_seen=func.now(), team_id=team.team_id, user_id=user.user_id, member_name=member_name or user.username))
    db.commit()
    return team, invite


def join(db: Session, user: User, code: str, member_name: str | None) -> Team | None:
    # Serialize redemption with rotation so a replaced code cannot admit a new member.
    team = db.scalar(select(Team).where(Team.invite_code_hash == digest(code)).with_for_update())
    if team is None:
        return None
    members = db.execute(select(Member.user_id, Member.slot).where(Member.team_id == team.team_id)).all()
    if any(row.user_id == user.user_id for row in members):
        return team
    occupied = {row.slot for row in members}
    slot = next((i for i in range(team.size) if i not in occupied), None)
    if slot is None:
        raise HTTPException(409, detail="팀 정원이 찼습니다")
    statement = insert(Member).values(slot=slot, last_seen=func.now(),
        team_id=team.team_id, user_id=user.user_id, member_name=member_name or user.username,
    ).on_conflict_do_nothing(constraint="uq_member_team_user")
    db.execute(statement)
    db.commit()
    return team


def my_teams(db: Session, user_id: int):
    query = select(
        Team.team_id, Team.team_name, Member.member_id.label("my_member_id"),
        (Team.owner_id == user_id).label("is_owner"),
    ).join(Member).where(Member.user_id == user_id).order_by(Team.team_id)
    return db.execute(query).mappings().all()


def member_team(db: Session, team_id: int, user_id: int) -> Team | None:
    return db.scalar(select(Team).join(Member).where(Team.team_id == team_id, Member.user_id == user_id))


def members(db: Session, team_id: int):
    return db.scalars(select(Member).where(Member.team_id == team_id).order_by(Member.member_id)).all()
