import asyncio
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from app.core.security import token_user_id
from app.database import SessionLocal
from app.dependencies import CurrentUser, Database
from app.dependencies import TeamId
from app.schemas.auth import AuthError
from app.schemas.status import MemberStatus, StatusSnapshot, StatusUpdate
from app.services.status import set_status, snapshot


router = APIRouter(prefix="/api/v1/teams", tags=["Team status"], responses={401: {"model": AuthError}, 404: {"model": AuthError}})
POLL_SECONDS = 1.0


@router.get("/{team_id}/statuses", response_model=StatusSnapshot)
def team_statuses(team_id: TeamId, user: CurrentUser, db: Database):
    result = snapshot(db, team_id, user.user_id)
    if result is None:
        raise HTTPException(404, detail="team_not_found")
    return result


@router.put("/{team_id}/members/me/status", response_model=MemberStatus)
def update_status(team_id: TeamId, body: StatusUpdate, user: CurrentUser, db: Database):
    result = set_status(db, team_id, user.user_id, body.status_code, body.status_until)
    if result is None:
        raise HTTPException(404, detail="team_not_found")
    return result


def session_factory() -> sessionmaker:
    return SessionLocal


def socket_snapshot(factory: sessionmaker, team_id: int, token: str):
    user_id = token_user_id(token)
    with factory() as db:
        return snapshot(db, team_id, user_id)


@router.websocket("/{team_id}/statuses/ws")
async def status_stream(socket: WebSocket, team_id: TeamId, factory: Annotated[sessionmaker, Depends(session_factory)]):
    scheme, _, token = socket.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        await socket.close(code=1008)
        return

    previous = None
    try:
        while True:
            current = await run_in_threadpool(socket_snapshot, factory, team_id, token)
            if current is None:
                await socket.close(code=1008)
                return
            if previous is None:
                await socket.accept()
            if current != previous:
                await socket.send_text(current.model_dump_json())
                previous = current
            try:
                message = await asyncio.wait_for(socket.receive(), timeout=POLL_SECONDS)
            except TimeoutError:
                continue
            if message["type"] != "websocket.disconnect":
                await socket.close(code=1008, reason="Read-only stream")
            return
    except jwt.InvalidTokenError:
        await socket.close(code=1008)
    except WebSocketDisconnect:
        pass
    except SQLAlchemyError:
        await socket.close(code=1011)
