import asyncio
import hashlib
from datetime import datetime, timezone
from typing import Annotated, Literal
from urllib.parse import quote
from uuid import UUID

import anyio
from fastapi import APIRouter, Header, HTTPException, Path, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from starlette.responses import StreamingResponse

from app.dependencies import Database, MyMember
from app.models import Parcel
from app.schemas.auth import AuthError
from app.schemas.parcel import ParcelInfo
from app.services import parcel as service


router = APIRouter(prefix="/api/v1/teams/{team_id}/parcels", tags=["Parcels"],
                   responses={401: {"model": AuthError}, 404: {"model": AuthError}})
MemberId = Annotated[int, Query(ge=1, le=2147483647)]
binary = {"content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}}}


async def copy_body(request: Request, output):
    size = 0
    digest = hashlib.sha256()
    async for chunk in request.stream():
        size += len(chunk)
        if size > service.MAX_BYTES:
            raise HTTPException(413, detail="parcel_too_large")
        digest.update(chunk)
        if output is not None:
            await output.write(chunk)
    return size, digest.hexdigest()


@router.post("", status_code=201, response_model=ParcelInfo,
             openapi_extra={"requestBody": {"required": True, **binary}},
             responses={200: {"model": ParcelInfo}, 409: {"model": AuthError}, 413: {"model": AuthError}})
async def upload(request: Request, response: Response, member: MyMember, db: Database,
                 to_member_id: MemberId, idempotency_key: Annotated[UUID, Header()],
                 x_file_name: Annotated[str, Header(max_length=2160)]):
    if request.headers.get("content-type", "").split(";")[0].lower() != "application/octet-stream":
        raise HTTPException(415, detail="binary_body_required")
    length = request.headers.get("content-length")
    if length and (not length.isascii() or not length.isdecimal() or len(length) > 19):
        raise HTTPException(400, detail="invalid_content_length")
    if length and int(length) > service.MAX_BYTES:
        raise HTTPException(413, detail="parcel_too_large")
    name = service.filename(x_file_name)
    parcel = await run_in_threadpool(service.reserve, db, member, to_member_id, idempotency_key, name)
    path = service.path_for(parcel)
    pending = parcel.sent_at is None
    try:
        async with asyncio.timeout(600):
            if pending:
                await run_in_threadpool(path.parent.mkdir, parents=True, exist_ok=True)
                async with await anyio.open_file(path, "wb") as output:
                    size, digest = await copy_body(request, output)
            else:
                size, digest = await copy_body(request, None)
        if length and size != int(length):
            raise HTTPException(400, detail="size_mismatch")
    except BaseException as exc:
        if pending:
            with anyio.CancelScope(shield=True):
                await run_in_threadpool(path.unlink, missing_ok=True)
                await run_in_threadpool(db.delete, parcel)
                await run_in_threadpool(db.commit)
        if isinstance(exc, TimeoutError):
            raise HTTPException(408, detail="upload_timeout") from exc
        raise
    if pending:
        parcel.sent_at = datetime.now(timezone.utc)
        parcel.expires_at = parcel.sent_at + service.RETENTION
        parcel.file_size, parcel.sha256 = size, digest
    elif parcel.sha256 != digest or parcel.file_size != size:
        raise HTTPException(409, detail="request_id_conflict")
    else:
        response.status_code = 200
    await run_in_threadpool(db.commit)
    return parcel


@router.get("", response_model=list[ParcelInfo])
def mailbox(member: MyMember, db: Database, box: Literal["inbox", "sent"] = "inbox",
            before_id: Annotated[int | None, Query(ge=1, le=2147483647)] = None,
            limit: Annotated[int, Query(ge=1, le=100)] = 30):
    return service.mailbox(db, member, box, before_id, limit)


class Download(StreamingResponse):
    def __init__(self, file, parcel: Parcel):
        self.file = file
        chunks = iter(lambda: file.read(128 * 1024), b"")
        super().__init__(chunks, media_type="application/octet-stream", headers={
            "Content-Disposition": "attachment; filename*=UTF-8''" + quote(parcel.file_name, safe=""),
            "Content-Length": str(parcel.file_size), "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        })

    async def __call__(self, scope, receive, send):
        try:
            await super().__call__(scope, receive, send)
        finally:
            self.file.close()


@router.get("/{parcel_id}/download", response_class=StreamingResponse, responses={200: binary})
def download(parcel_id: Annotated[int, Path(ge=1, le=2147483647)], member: MyMember, db: Database):
    parcel = db.scalar(select(Parcel).where(
        Parcel.team_id == member.team_id, Parcel.to_member_id == member.member_id,
        Parcel.parcel_id == parcel_id, Parcel.sent_at.is_not(None),
    ).with_for_update())
    if parcel is None or parcel.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(404, detail="parcel_not_found")
    try:
        file = service.path_for(parcel).open("rb")
    except FileNotFoundError:
        raise HTTPException(503, detail="file_unavailable") from None
    try:
        parcel.opened_at = parcel.opened_at or datetime.now(timezone.utc)
        db.commit()
        return Download(file, parcel)
    except BaseException:
        file.close()
        raise
