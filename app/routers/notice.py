from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, Response

from app.dependencies import Database, MyMember
from app.models import Notice
from app.services.village import authored_row
from app.schemas.auth import AuthError
from app.schemas.notice import CheckInfo, CreateNotice, NoticeEdit, NoticeInfo
from app.services import notice as service


router = APIRouter(prefix="/api/v1/teams/{team_id}/notices", tags=["Notices"],
                   responses={401: {"model": AuthError}, 404: {"model": AuthError}})


@router.post("", response_model=NoticeInfo, status_code=201,
             responses={200: {"model": NoticeInfo}, 409: {"model": AuthError}})
def create(body: CreateNotice, member: MyMember, db: Database, response: Response):
    try:
        notice, created = service.create(db, member, body)
    except service.RequestConflict:
        raise HTTPException(409, detail="request_id_conflict") from None
    if not created:
        response.status_code = 200
    return notice


@router.get("", response_model=list[NoticeInfo])
def list_notices(member: MyMember, db: Database, before_id: Annotated[int | None, Query(ge=1, le=2147483647)] = None,
                 limit: Annotated[int, Query(ge=1, le=100)] = 30):
    return service.list_notices(db, member, before_id, limit)


@router.patch("/{notice_id}")
def edit(notice_id: int, body: NoticeEdit, member: MyMember, db: Database):
    notice = authored_row(db, member, Notice.notice_id, notice_id)
    notice.body_text = body.body_text
    db.commit()
    return {"ok": True}


@router.delete("/{notice_id}")
def remove(notice_id: int, member: MyMember, db: Database):
    notice = authored_row(db, member, Notice.notice_id, notice_id)
    service.delete(db, notice)
    return {"ok": True}


@router.put("/{notice_id}/check", response_model=CheckInfo)
def confirm(notice_id: Annotated[int, Path(ge=1, le=2147483647)], member: MyMember, db: Database):
    receipt = service.confirm(db, member, notice_id)
    if receipt is None:
        raise HTTPException(404, detail="notice_not_found")
    return receipt
