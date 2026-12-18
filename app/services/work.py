from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select, update, func
from sqlalchemy.dialects.postgresql import insert

from app.models import Mail, Member, Team
from app.models.work import Attendance, WorkItem, WorkLog, WorkSession

KST = timezone(timedelta(hours=9))
LIMIT = timedelta(hours=12)


def attend(db, member_id):
    stmt = insert(Attendance).values(member_id=member_id, day=datetime.now(KST).date())
    db.execute(stmt.on_conflict_do_nothing())


def teammate(db, team, member_id):
    if not db.scalar(select(Member.member_id).where(Member.team_id == team, Member.member_id == member_id)):
        raise HTTPException(422, "같은 마을의 팀원을 선택해 주세요.")


def serialize(row):
    return {c.name: getattr(row, c.name) for c in row.__table__.columns if c.name != "request_id"}


def create(db, member, body):
    teammate(db, member.team_id, body.assignee)
    stmt = insert(WorkItem).values(**body.model_dump(), team_id=member.team_id, creator=member.member_id,
                                   phase="todo", help="", link="", version=1)
    db.execute(stmt.on_conflict_do_nothing(index_elements=["creator", "request_id"]))
    item = db.scalar(select(WorkItem).where(WorkItem.creator == member.member_id, WorkItem.request_id == body.request_id))
    db.commit()
    return serialize(item)


def change(db, member, task_id, body):
    team, me = member.team_id, member.member_id
    # Serialize task switches and review delivery within a village.
    db.scalar(select(Team.team_id).where(Team.team_id == team).with_for_update())
    task = db.scalar(select(WorkItem).where(WorkItem.team_id == team, WorkItem.id == task_id))
    if not task or task.phase == "cancelled":
        raise HTTPException(404, "작업을 찾을 수 없어요.")
    if body.version != task.version:
        raise HTTPException(409, "작업이 변경됐어요. 새 상태를 확인해 주세요.")
    now = datetime.now(timezone.utc)
    action = body.action
    phase = task.phase
    if action in {"note_done", "note_cancel"}:
        log = db.scalar(select(WorkLog).where(WorkLog.task == task.id, WorkLog.id == body.log_id))
        if not log or log.note_state not in {"open", "done"}:
            raise HTTPException(404, "메모를 찾을 수 없어요.")
        if log.author != me:
            raise HTTPException(403, "작성한 사람만 메모를 변경할 수 있어요.")
        log.note_state = "done" if action == "note_done" else "cancelled"
        task.version += 1
        db.commit()
        return serialize(task)
    if phase == "done" and action != "cancel":
        raise HTTPException(409, "이미 완료된 작업이에요.")
    if action == "start" and phase == "review":
        raise HTTPException(409, "검토 중인 작업이에요.")
    if action in {"return", "done"} and phase == "review":
        allowed = me == task.reviewer
    elif action == "cancel":
        allowed = me in {task.assignee, task.creator}
    elif action in {"note", "stop"} or (action == "start" and task.room):
        allowed = True
    else:
        allowed = me == task.assignee
    if not allowed:
        raise HTTPException(403, "이 작업을 변경할 권한이 없어요.")
    sessions = update(WorkSession).where(WorkSession.ended.is_(None))
    def finish(condition):
        db.execute(sessions.where(condition).values(ended=func.least(now, WorkSession.started + LIMIT)))
    if action == "start":
        current = db.scalar(select(WorkSession).where(WorkSession.member_id == me, WorkSession.ended.is_(None)))
        if not current or current.task != task.id or current.started + LIMIT <= now:
            finish(WorkSession.member_id == me)
            db.add(WorkSession(task=task.id, member_id=me, started=now))
        attend(db, me)
        task.phase = "doing"
    elif action == "stop":
        finish((WorkSession.member_id == me) & (WorkSession.task == task.id))
    elif action == "help":
        task.help = body.note[:180]
    elif action == "review":
        teammate(db, team, body.reviewer)
        if body.reviewer == me:
            raise HTTPException(422, "검토할 다른 팀원을 선택해 주세요.")
        finish(WorkSession.task == task.id)
        task.reviewer, task.phase, task.help = body.reviewer, "review", ""
        task.link = str(body.link or "")
        db.add(Mail(team_id=team, from_member_id=me, to_member_id=body.reviewer, client_request_id=uuid4(),
                    mail_kind="note", body_text=("작업 보드 검토 요청 · " + task.title)[:100]))
    elif action == "return":
        if phase != "review":
            raise HTTPException(409, "검토 요청이 없어요.")
        task.phase, task.reviewer = "doing", None
    elif action in {"done", "cancel"}:
        finish(WorkSession.task == task.id)
        task.phase, task.help = ("done" if action == "done" else "cancelled"), ""
    if action in {"note", "return"} and not body.note:
        raise HTTPException(422, "전달할 내용을 입력해 주세요.")
    labels = {"start":"작업 시작", "stop":"작업 중지", "help":"도움 요청" if body.note else "도움 해결",
              "review":"검토 요청", "return":"수정 요청", "done":"작업 완료", "cancel":"작업 취소", "note":"작업 기록"}
    db.add(WorkLog(task=task.id, author=me, note=labels[action] + (" · " + body.note if body.note else ""),
                   note_state="open" if action == "note" else None))
    task.version += 1
    db.commit()
    return serialize(task)
