from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Response
from sqlalchemy import select

from app.dependencies import MyMember, Database
from app.models import Member
from app.models.work import Attendance, WorkItem, WorkLog, WorkSession
from app.schemas.work import NewWork, WorkAction
from app.services import work

router = APIRouter(prefix="/api/v1/teams/{team_id}/work", tags=["Work"])


@router.post("")
def create(body: NewWork, member: MyMember, db: Database):
    return work.create(db, member, body)


@router.post("/{task_id}")
def change(task_id: int, body: WorkAction, member: MyMember, db: Database):
    return work.change(db, member, task_id, body)


@router.get("")
def board(member: MyMember, db: Database, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    team = member.team_id
    now = datetime.now(timezone.utc)
    visible = (WorkItem.team_id == team, WorkItem.phase != "cancelled")
    items = db.scalars(select(WorkItem).where(*visible).order_by(WorkItem.id.desc())).all()
    scope = select(WorkItem.id).where(*visible)
    logs = db.scalars(select(WorkLog).where(WorkLog.task.in_(scope), WorkLog.note_state.is_distinct_from("cancelled"))
                      .order_by(WorkLog.id.desc()).limit(100))
    since = datetime.combine(now.astimezone(work.KST).date()-timedelta(days=90), datetime.min.time(), work.KST)
    active = db.scalars(select(WorkSession).where(WorkSession.task.in_(scope), WorkSession.ended.is_(None),
                                                   WorkSession.started > now-work.LIMIT))
    sessions = db.scalars(select(WorkSession).where(WorkSession.member_id == member.member_id,
                                                     WorkSession.started >= since-work.LIMIT))
    days = {}
    breakdown = {}
    for s in sessions:
        end = min(s.ended or now, s.started + work.LIMIT)
        at = max(s.started, since).astimezone(work.KST)
        while at < end:
            day = at.date().isoformat()
            midnight = at.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
            until = min(midnight, end)
            seconds = int((until-at).total_seconds())
            days[day] = days.get(day, 0) + seconds
            per_task = breakdown.setdefault(day, {})
            per_task[s.task] = per_task.get(s.task, 0) + seconds
            at = until
    attendance = db.scalars(select(Attendance.day).where(Attendance.member_id == member.member_id, Attendance.day >= since.date()))
    return dict(now=now, me=member.member_id, supports_work_actions=True, items=[work.serialize(t) for t in items],
                active=[work.serialize(s) for s in active], days=days, breakdown=breakdown, attendance=list(attendance), logs=[work.serialize(log) for log in logs],
                members=[dict(id=m.member_id, name=m.member_name) for m in db.scalars(select(Member).where(Member.team_id == team))])
