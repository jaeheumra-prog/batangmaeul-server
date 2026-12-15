from fastapi import APIRouter, HTTPException, Response

from app.dependencies import Database, MyMember
from app.models import Team
from app.schemas.meeting_lab import Draft, MeetingLink, MeetingMemo
from app.services import meeting_lab as lab


router = APIRouter(prefix="/api/v1/teams/{team_id}")


@router.get("/meeting-features")
def features(member: MyMember):
    openai = bool(lab.settings.openai_api_key)
    return {"ai_drafts": openai, "providers": {"openai": openai, "gemini": bool(lab.settings.gemini_api_key)}}


@router.get("/rtc/attendance")
async def attendance(member: MyMember, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return await lab.attendance(member.team_id)


@router.post("/rtc/token")
def rtc(member: MyMember, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return lab.ticket(member)


@router.put("/meeting-link", response_model=MeetingLink)
def link(body: MeetingLink, member: MyMember, db: Database):
    team = db.get(Team, member.team_id)
    if team.owner_id != member.user_id:
        raise HTTPException(403, "owner_required")
    team.meeting_url = body.meeting_url
    db.commit()
    return body


@router.post("/ai/meeting-draft", response_model=Draft)
async def draft(body: MeetingMemo, member: MyMember, response: Response):
    response.headers["Cache-Control"] = "no-store"
    return await lab.draft(member.team_id, body.notes, body.provider)
