from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Query, Response

from app.dependencies import Database, MyMember
from app.schemas.auth import AuthError
from app.schemas.mail import MailInfo, SendMail
from app.services import mail as service


router = APIRouter(prefix="/api/v1/teams/{team_id}/mail", tags=["Mail"],
                   responses={401: {"model": AuthError}, 404: {"model": AuthError}})


@router.post("", response_model=MailInfo, status_code=201,
             responses={200: {"model": MailInfo, "description": "Already sent"}, 409: {"model": AuthError}})
def send(body: SendMail, member: MyMember, db: Database, response: Response):
    try:
        result = service.send(db, member, body)
    except service.RequestConflict:
        raise HTTPException(409, detail="request_id_conflict") from None
    if result is None:
        raise HTTPException(404, detail="recipient_not_found")
    mail, created = result
    if not created:
        response.status_code = 200
    return mail


@router.get("", response_model=list[MailInfo])
def mailbox(member: MyMember, db: Database, box: Literal["inbox", "sent"] = "inbox",
            before_id: Annotated[int | None, Query(ge=1, le=2147483647)] = None,
            limit: Annotated[int, Query(ge=1, le=100)] = 30):
    return service.mailbox(db, member, box, before_id, limit)


@router.put("/{mail_id}/read", response_model=MailInfo)
def read(mail_id: Annotated[int, Path(ge=1, le=2147483647)], member: MyMember, db: Database):
    mail = service.mark_read(db, member, mail_id)
    if mail is None:
        raise HTTPException(404, detail="mail_not_found")
    return mail
