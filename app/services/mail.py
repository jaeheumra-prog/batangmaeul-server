from typing import Literal

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Mail, Member
from app.schemas.mail import SendMail


class RequestConflict(Exception):
    pass


def send(db: Session, sender: Member, body: SendMail) -> tuple[Mail, bool] | None:
    recipient = db.scalar(select(Member.member_id).where(
        Member.team_id == sender.team_id, Member.member_id == body.to_member_id,
    ))
    if recipient is None:
        return None
    statement = insert(Mail).values(
        team_id=sender.team_id, from_member_id=sender.member_id, **body.model_dump(),
    ).on_conflict_do_nothing(constraint="uq_mail_sender_request").returning(Mail)
    mail = db.scalar(statement)
    created = mail is not None
    if not created:
        mail = db.scalars(select(Mail).where(
            Mail.from_member_id == sender.member_id, Mail.client_request_id == body.client_request_id,
        )).one()
        if (mail.to_member_id, mail.mail_kind, mail.body_text) != (recipient, body.mail_kind, body.body_text):
            raise RequestConflict
    db.commit()
    return mail, created


def mailbox(db: Session, member: Member, box: Literal["inbox", "sent"], before_id: int | None, limit: int):
    participant = Mail.to_member_id if box == "inbox" else Mail.from_member_id
    query = select(Mail).where(Mail.team_id == member.team_id, participant == member.member_id)
    if before_id is not None:
        query = query.where(Mail.mail_id < before_id)
    return db.scalars(query.order_by(Mail.mail_id.desc()).limit(limit)).all()


def mark_read(db: Session, recipient: Member, mail_id: int) -> Mail | None:
    statement = update(Mail).where(
        Mail.mail_id == mail_id, Mail.team_id == recipient.team_id, Mail.to_member_id == recipient.member_id,
    ).values(read_at=func.coalesce(Mail.read_at, func.clock_timestamp())).returning(Mail)
    mail = db.scalar(statement)
    db.commit()
    return mail
