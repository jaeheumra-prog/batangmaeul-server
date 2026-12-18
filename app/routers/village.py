from datetime import timedelta

from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert

from app.dependencies import Database, MyMember
from app.models import Member, Team
from app.models.village import Bulb, Schedule, Together
from app.schemas.village import BulbInput, Focus, MemberLook, Progress, ScheduleEdit, ScheduleInput
from app.schemas.team import MeetingLink
from app.services.work import attend
from app.services.village import STATE, authored_row

router = APIRouter(prefix="/api/v1/teams/{team_id}", tags=["Village"])


@router.get("/state")
def state(member: MyMember, db: Database, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    return db.scalar(STATE, {"team_id": member.team_id, "viewer": member.member_id})


@router.put("/members/me/seen")
def seen(member: MyMember, db: Database):
    attend(db, member.member_id)
    member.last_seen = func.now()
    db.commit()
    return {"ok": True}


@router.delete("/members/me/seen")
def offline(member: MyMember, db: Database):
    member.last_seen = None
    db.commit()
    return {"ok": True}


@router.put("/meeting_url")
def set_meeting_url(body: MeetingLink, member: MyMember, db: Database):
    db.execute(update(Team).where(Team.team_id == member.team_id).values(meeting_url=body.meeting_url))
    db.commit()
    return {"ok": True}


@router.put("/members/me/look")
def save_look(body: MemberLook, member: MyMember, db: Database):
    db.execute(update(Member).where(Member.member_id == member.member_id)
               .values(**body.model_dump(exclude_unset=True)))
    db.commit()
    return {"ok": True}


@router.put("/members/me/focus")
def focus(body: Focus, member: MyMember, db: Database):
    member.focus_mode = body.on
    member.last_seen = func.now()
    db.commit()
    return {"ok": True}


@router.post("/schedules")
def schedule(body: ScheduleInput, member: MyMember, db: Database):
    values = body.model_dump()
    db.execute(insert(Schedule).values(**values, team_id=member.team_id, author_id=member.member_id)
               .on_conflict_do_nothing(constraint="uq_schedule_request"))
    row = db.scalar(select(Schedule).where(Schedule.author_id == member.member_id, Schedule.request_id == body.request_id))
    if any(getattr(row, key) != value for key, value in values.items()):
        raise HTTPException(409, detail="request_id_conflict")
    db.commit()
    return {"id": row.id}


@router.patch("/schedules/{schedule_id}")
def edit_schedule(schedule_id: int, body: ScheduleEdit, member: MyMember, db: Database):
    row = authored_row(db, member, Schedule.id, schedule_id)
    if not body.valid_for(row.kind):
        raise HTTPException(422, detail="invalid_duration")
    row.title, row.start_at, row.duration_min = body.title, body.start_at, body.duration_min
    db.commit()
    return {"ok": True}


@router.delete("/schedules/{schedule_id}")
def delete_schedule(schedule_id: int, member: MyMember, db: Database):
    db.delete(authored_row(db, member, Schedule.id, schedule_id))
    db.commit()
    return {"ok": True}


def require_leader(db, member):
    team = db.scalar(select(Team).where(Team.team_id == member.team_id).with_for_update())
    leader = db.scalar(select(func.min(Member.member_id)).where(Member.team_id == team.team_id,
                       Member.last_seen >= func.clock_timestamp() - timedelta(seconds=60)))
    if leader != member.member_id:
        raise HTTPException(409, detail="현재 온라인 리더만 저장할 수 있습니다")
    return team


@router.put("/together")
def progress(body: Progress, member: MyMember, db: Database):
    team = require_leader(db, member)
    if body.max_members > team.size:
        raise HTTPException(422, detail="max_members exceeds team size")
    values = dict(**body.model_dump(), updated_by=member.member_id, updated_at=func.now())
    db.execute(insert(Together).values(team_id=team.team_id, **values)
               .on_conflict_do_update(index_elements=[Together.team_id], set_=values))
    db.commit()
    return {"ok": True}


@router.post("/bulbs")
def bulb(body: BulbInput, member: MyMember, db: Database):
    team = require_leader(db, member)
    if body.member_count > team.size:
        raise HTTPException(422, detail="member_count exceeds team size")
    db.execute(insert(Bulb).values(team_id=team.team_id, **body.model_dump())
               .on_conflict_do_nothing(constraint="uq_bulb_slot"))
    row = db.scalar(select(Bulb).where(Bulb.team_id == team.team_id, Bulb.slot_start == body.slot_start))
    if row.kind != body.kind or row.member_count != body.member_count:
        raise HTTPException(409, detail="slot_conflict")
    db.commit()
    return {"id": row.id}
