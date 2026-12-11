import logging
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path, PureWindowsPath
from urllib.parse import unquote
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import BASE_DIR
from app.models import Member, Parcel


ROOT = BASE_DIR / "storage" / "parcels"
MAX_BYTES = 52_428_800
RETENTION = timedelta(days=7)
logger = logging.getLogger(__name__)


def filename(header: str) -> str:
    try:
        if not header.isascii() or re.search(r"%(?![0-9A-Fa-f]{2})", header):
            raise ValueError
        name = unquote(header, errors="strict")
        if (not 1 <= len(name) <= 180 or not name.strip() or not name.isprintable()
                or name.endswith((" ", ".")) or any(c in '<>:"/\\|?*' for c in name)
                or PureWindowsPath(name).is_reserved()):
            raise ValueError
        return name
    except ValueError:
        raise HTTPException(422, detail="invalid_file_name") from None


def path_for(parcel: Parcel) -> Path:
    return ROOT / parcel.storage_key.hex


def reserve(db: Session, sender: Member, recipient_id: int, request_id: UUID, name: str) -> Parcel:
    recipient = db.scalar(select(Member.member_id).where(Member.member_id == recipient_id, Member.team_id == sender.team_id))
    if recipient is None:
        raise HTTPException(404, detail="recipient_not_found")
    key = (Parcel.from_member_id == sender.member_id, Parcel.request_id == request_id)
    # Persist ownership of the disk file before creating it. A crash leaves a recoverable pending row.
    db.execute(insert(Parcel).values(
        team_id=sender.team_id, from_member_id=sender.member_id, to_member_id=recipient_id,
        request_id=request_id, storage_key=uuid4(), file_name=name,
        expires_at=datetime.now(timezone.utc) + RETENTION,
    ).on_conflict_do_nothing(constraint="uq_parcel_request"))
    db.commit()
    parcel = db.scalar(select(Parcel).where(*key).with_for_update())
    if parcel is None:
        raise HTTPException(409, detail="retry_upload")
    if parcel.file_name != name or parcel.to_member_id != recipient_id:
        raise HTTPException(409, detail="request_id_conflict")
    if parcel.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(410, detail="parcel_expired")
    return parcel


def mailbox(db: Session, member: Member, box: str, before_id: int | None, limit: int):
    participant = Parcel.to_member_id if box == "inbox" else Parcel.from_member_id
    query = select(Parcel).where(Parcel.team_id == member.team_id, participant == member.member_id,
                                 Parcel.sent_at.is_not(None), Parcel.expires_at > func.clock_timestamp())
    if before_id is not None:
        query = query.where(Parcel.parcel_id < before_id)
    return db.scalars(query.order_by(Parcel.parcel_id.desc()).limit(limit)).all()


def purge_expired(db: Session) -> int:
    now = datetime.now(timezone.utc)
    rows = db.scalars(select(Parcel).where(Parcel.expires_at <= now).order_by(Parcel.expires_at)
                      .limit(100).with_for_update(skip_locked=True)).all()
    removed = 0
    for row in rows:
        try:
            path_for(row).unlink(missing_ok=True)
        except OSError:
            logger.warning("Parcel %s cleanup deferred", row.parcel_id)
            continue
        db.delete(row)
        removed += 1
    db.commit()
    return removed
