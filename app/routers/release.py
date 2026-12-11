from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.dependencies import AdminUser, Database
from app.models.release import WindowsRelease

router = APIRouter(prefix="/api/v1/admin/windows-release", tags=["Administration"])


class ReleaseStatus(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    request_id: int
    status: str
    source_commit: str
    version: str
    detail: str


class WorkerReport(BaseModel):
    request_id: int = Field(ge=1)
    status: Literal["building", "published", "unchanged", "failed"]
    source_commit: str = Field(pattern=r"^([a-f0-9]{40})?$")
    version: str = Field(max_length=32, pattern=r"^(v[0-9]+\.[0-9]+\.[0-9]+)?$")
    detail: str = Field(max_length=160)


def current(db, *, lock=False):
    query = select(WindowsRelease).where(WindowsRelease.id == 1)
    return db.scalars(query.with_for_update() if lock else query).one()


@router.get("", response_model=ReleaseStatus)
def status(user: AdminUser, db: Database):
    return current(db)


@router.post("", response_model=ReleaseStatus)
def request_build(user: AdminUser, db: Database):
    job = current(db, lock=True)
    if job.status not in ("queued", "building"):
        job.request_id += 1
        job.status = "queued"
        job.version = job.source_commit = job.detail = ""
        db.commit()
    return job


@router.put("", response_model=ReleaseStatus)
def report(body: WorkerReport, user: AdminUser, db: Database):
    job = current(db, lock=True)
    if job.request_id != body.request_id or job.status not in ("queued", "building"):
        raise HTTPException(409, detail="stale_release_request")
    if job.source_commit and job.source_commit != body.source_commit:
        raise HTTPException(409, detail="release_commit_changed")
    if body.status != "failed" and (not body.source_commit or not body.version):
        raise HTTPException(422, detail="missing_release_target")
    job.status, job.source_commit, job.version = body.status, body.source_commit, body.version
    job.detail = body.detail
    db.commit()
    return job
