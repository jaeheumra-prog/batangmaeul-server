from calendar import monthrange
from datetime import date

from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.dependencies import CurrentUser, Database
from app.models.checklist import PersonalTodo
from app.schemas.checklist import CheckTodo, NewTodo, TodoView, WriteMemo

router = APIRouter(prefix="/api/v1/me/checklist", tags=["Personal checklist"])


@router.get("", response_model=list[TodoView])
def month_items(month: date, user: CurrentUser, db: Database, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    last = monthrange(month.year, month.month)[1]
    return db.scalars(select(PersonalTodo).where(
        PersonalTodo.owner_id == user.user_id,
        PersonalTodo.day.between(month.replace(day=1), month.replace(day=last)),
    ).order_by(PersonalTodo.day, PersonalTodo.id)).all()


@router.post("", response_model=TodoView)
def create(body: NewTodo, user: CurrentUser, db: Database):
    stmt = insert(PersonalTodo).values(owner_id=user.user_id, **body.model_dump())
    db.execute(stmt.on_conflict_do_nothing(index_elements=["owner_id", "request_id"]))
    row = db.scalar(select(PersonalTodo).where(PersonalTodo.owner_id == user.user_id,
                                              PersonalTodo.request_id == body.request_id))
    db.commit()
    return row


@router.patch("/{item_id}", response_model=TodoView)
def edit(item_id: int, body: CheckTodo | WriteMemo, user: CurrentUser, db: Database):
    row = db.scalar(select(PersonalTodo).where(PersonalTodo.owner_id == user.user_id,
                                              PersonalTodo.id == item_id).with_for_update())
    if row is None:
        raise HTTPException(404, "할 일을 찾을 수 없어요.")
    if row.version != body.version:
        raise HTTPException(409, "다른 창에서 수정했어요. 최신 내용을 확인하고 다시 저장해 주세요.")
    if isinstance(body, CheckTodo):
        row.done = body.done
    else:
        row.memo = body.memo
    row.version += 1
    db.commit()
    return row
