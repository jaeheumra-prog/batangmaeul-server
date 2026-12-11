import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal
from app.services.parcel import purge_expired


logger = logging.getLogger(__name__)


def sweep():
    with SessionLocal() as db:
        return purge_expired(db)


async def cleanup_loop(stop: asyncio.Event):
    while not stop.is_set():
        try:
            count = await run_in_threadpool(sweep)
            if count == 100:
                continue
        except (SQLAlchemyError, OSError) as exc:
            logger.warning("Parcel cleanup will retry (%s)", type(exc).__name__)
        try:
            await asyncio.wait_for(stop.wait(), timeout=60)
        except TimeoutError:
            pass


@asynccontextmanager
async def lifespan(app):
    stop = asyncio.Event()
    task = asyncio.create_task(cleanup_loop(stop))
    try:
        yield
    finally:
        stop.set()
        await task
