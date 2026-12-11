"""Run from the repository root with python -m test_client.server."""

import os
import secrets
import subprocess
import sys
from pathlib import Path
from time import monotonic

import uvicorn
from fastapi import HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine, text
from starlette.datastructures import Headers
from starlette.middleware.trustedhost import TrustedHostMiddleware


DATABASE = "elf_village_webqa"
PORT = 8010
ORIGIN = f"http://127.0.0.1:{PORT}"


def main():
    from app.config import settings

    if settings.db_host not in {"127.0.0.1", "localhost", "::1"} or settings.postgres_db == DATABASE:
        raise SystemExit("Start from a local development configuration with a separate development database.")
    admin = create_engine(settings.database_url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        if not conn.scalar(text("SELECT 1 FROM pg_database WHERE datname=:db"), {"db": DATABASE}):
            conn.exec_driver_sql(f'CREATE DATABASE "{DATABASE}"')
    admin.dispose()
    env = {**os.environ, "POSTGRES_DB": DATABASE, "APP_ENV": "webqa", "JWT_SECRET": secrets.token_urlsafe(48)}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], env=env, check=True)
    # Fresh interpreter: settings, engine and auth all bind to the QA environment.
    subprocess.run([sys.executable, "-m", "test_client.server", "--serve"], env=env, check=True)


def serve():
    from app.config import settings, BASE_DIR
    from app.dependencies import Bearer, CurrentUser
    from app.main import app
    from app.services import parcel

    if settings.app_env != "webqa" or settings.postgres_db != DATABASE or settings.db_host not in {"localhost", "127.0.0.1", "::1"}:
        raise SystemExit("Refusing to serve outside the dedicated local QA environment.")
    parcel.ROOT = BASE_DIR / "storage" / "webqa" / "parcels"
    tickets = {}

    @app.post("/webqa/tickets/{team_id}", include_in_schema=False)
    async def ticket(team_id: int, request: Request, response: Response, user: CurrentUser, credentials: Bearer):
        if request.headers.get("origin") != ORIGIN:
            raise HTTPException(403)
        now = monotonic()
        for key in [key for key, (_, _, expires) in tickets.items() if expires <= now]:
            tickets.pop(key)
        key = secrets.token_urlsafe(24)
        tickets[key] = (f"/api/v1/teams/{team_id}/statuses/ws", credentials.credentials, now + 15)
        response.headers["Cache-Control"] = "no-store"
        return {"ticket": key}

    app.mount("/qa", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="qa")

    async def browser_adapter(scope, receive, send):
        if scope["type"] != "websocket":
            return await app(scope, receive, send)
        headers = Headers(scope=scope)
        protocols = scope.get("subprotocols", [])
        if headers.get("origin") != ORIGIN or len(protocols) != 2 or protocols[0] != "elf-qa":
            return await send({"type": "websocket.close", "code": 1008})
        entry = tickets.pop(protocols[1], None)
        if not entry or entry[0] != scope["path"] or entry[2] <= monotonic():
            return await send({"type": "websocket.close", "code": 1008})
        forwarded = dict(scope, headers=[(k, v) for k, v in scope["headers"] if k != b"authorization"]
                         + [(b"authorization", ("Bearer " + entry[1]).encode("ascii"))])

        async def select_protocol(message):
            if message["type"] == "websocket.accept":
                message = dict(message, subprotocol="elf-qa")
            await send(message)

        await app(forwarded, receive, select_protocol)

    uvicorn.run(TrustedHostMiddleware(browser_adapter, allowed_hosts=["127.0.0.1"]), host="127.0.0.1",
                port=PORT, access_log=False)


if __name__ == "__main__":
    serve() if sys.argv[1:] == ["--serve"] else main()
