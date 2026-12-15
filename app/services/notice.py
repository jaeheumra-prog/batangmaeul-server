from sqlalchemy import delete as delete_rows, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Member, Notice, NoticeCheck
from app.schemas.notice import CreateNotice


class RequestConflict(Exception):
    pass


def notice_query(member: Member):
    checks = select(func.count()).where(NoticeCheck.notice_id == Notice.notice_id).scalar_subquery()
    my_check = select(NoticeCheck.checked_at).where(
        NoticeCheck.notice_id == Notice.notice_id, NoticeCheck.member_id == member.member_id,
    ).scalar_subquery()
    return select(Notice.notice_id, Notice.team_id, Notice.author_id, Notice.body_text, Notice.created_at,
                  checks.label("check_count"), my_check.label("my_checked_at")).where(Notice.team_id == member.team_id)


def create(db: Session, member: Member, body: CreateNotice):
    statement = insert(Notice).values(team_id=member.team_id, author_id=member.member_id, **body.model_dump())
    notice_id = db.scalar(statement.on_conflict_do_nothing(constraint="uq_notice_author_request").returning(Notice.notice_id))
    created = notice_id is not None
    if created:
        db.add(NoticeCheck(team_id=member.team_id, member_id=member.member_id, notice_id=notice_id))
        db.flush()
    query = notice_query(member).where(Notice.author_id == member.member_id, Notice.client_request_id == body.client_request_id)
    row = db.execute(query).mappings().one()
    if row["body_text"] != body.body_text:
        raise RequestConflict
    db.commit()
    return row, created


def list_notices(db: Session, member: Member, before_id: int | None, limit: int):
    query = notice_query(member)
    if before_id is not None:
        query = query.where(Notice.notice_id < before_id)
    return db.execute(query.order_by(Notice.notice_id.desc()).limit(limit)).mappings().all()


def delete(db: Session, notice: Notice):
    db.execute(delete_rows(NoticeCheck).where(NoticeCheck.notice_id == notice.notice_id))
    db.delete(notice)
    db.commit()


def confirm(db: Session, member: Member, notice_id: int):
    target = select(Notice.notice_id).where(Notice.team_id == member.team_id, Notice.notice_id == notice_id)
    if db.scalar(target.with_for_update(read=True, key_share=True)) is None:
        return None
    statement = insert(NoticeCheck).values(team_id=member.team_id, member_id=member.member_id, notice_id=notice_id)
    db.execute(statement.on_conflict_do_nothing(constraint="uq_notice_check_member"))
    row = db.scalars(select(NoticeCheck).where(NoticeCheck.notice_id == notice_id,
                                               NoticeCheck.member_id == member.member_id)).one()
    db.commit()
    return row
