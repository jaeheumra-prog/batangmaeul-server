from fastapi import APIRouter, HTTPException, Response

from app.dependencies import CurrentUser, Database, TeamId
from app.schemas.auth import AuthError
from app.schemas.team import InviteInfo, MemberInfo, MyTeam, TeamCreate, TeamCreated, TeamInfo, TeamJoin
from app.services import team as teams


router = APIRouter(prefix="/api/v1/teams", tags=["Teams"], responses={401: {"model": AuthError}})


@router.post("", response_model=TeamCreated, status_code=201)
def create(body: TeamCreate, user: CurrentUser, db: Database, response: Response):
    team, invite = teams.create(db, user, body.team_name, body.member_name, body.size, body.meeting_url)
    response.headers["Cache-Control"] = "no-store"
    return TeamCreated(team_id=team.team_id, team_name=team.team_name, **invite.model_dump())


@router.get("", response_model=list[MyTeam])
def my_teams(user: CurrentUser, db: Database):
    return teams.my_teams(db, user.user_id)


@router.post("/join", response_model=TeamInfo, responses={404: {"model": AuthError}})
def join(body: TeamJoin, user: CurrentUser, db: Database):
    team = teams.join(db, user, body.invite_code, body.member_name)
    if team is None:
        raise HTTPException(404, detail="invalid_invite")
    return team


@router.get("/{team_id}/members", response_model=list[MemberInfo], responses={404: {"model": AuthError}})
def members(team_id: TeamId, user: CurrentUser, db: Database):
    if teams.member_team(db, team_id, user.user_id) is None:
        raise HTTPException(404, detail="team_not_found")
    return teams.members(db, team_id)


@router.post("/{team_id}/invite", response_model=InviteInfo, responses={403: {"model": AuthError}, 404: {"model": AuthError}})
def rotate_invite(team_id: TeamId, user: CurrentUser, db: Database, response: Response):
    team = teams.member_team(db, team_id, user.user_id)
    if team is None:
        raise HTTPException(404, detail="team_not_found")
    if team.owner_id != user.user_id:
        raise HTTPException(403, detail="owner_required")
    invite = teams.new_invite(team)
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return invite
