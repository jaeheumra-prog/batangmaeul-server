
import logging
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.routers.work import router as work_router
from app.routers.checklist import router as checklist_router
from app.database import engine
from app.routers.village import router as village_router
from app.routers.auth import router as auth_router
from app.routers.release import router as release_router
from app.routers.notice import router as notice_router
from app.routers.mail import router as mail_router
from app.routers.parcel import router as parcel_router
from app.tasks.parcel_cleanup import lifespan
from app.routers.status import router as status_router
from app.routers.team import router as team_router


logger = logging.getLogger(__name__)

app = FastAPI(
    lifespan=lifespan,
    title="Elf Village API",
    description="옆집 엘프 백엔드 서버",
    version="0.1.0"
)


app.include_router(work_router)
app.include_router(checklist_router)
app.include_router(village_router)
app.include_router(auth_router)
app.include_router(release_router)
app.include_router(team_router)
app.include_router(status_router)
app.include_router(mail_router)
app.include_router(parcel_router)
app.include_router(notice_router)


@app.middleware("http")
async def server_time(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Server-Time"] = datetime.now(timezone.utc).isoformat()
    # WebView2 retains heuristic caches between panel openings. Revalidate the
    # meeting shell and scripts together so old plaza.js cannot disable new eggs.
    path = request.url.path
    if (path == "/meeting" or path.startswith("/meeting/") or
            path == "/lab" or path.startswith("/lab/")):
        if path.endswith((".js", ".css", ".html", "/")) or path in {"/meeting", "/lab"}:
            response.headers["Cache-Control"] = "no-cache"
    # A still-fresh legacy HTML document never reaches the server, so changing
    # its cache headers is insufficient. Its existing team-list fetch can evict
    # that cached document once, without clearing memo storage or login cookies.
    if (request.method == "GET" and path == "/api/v1/teams" and response.status_code == 200
            and request.headers.get("sec-fetch-site") == "same-origin"
            and request.cookies.get("elf_meeting_assets") != "20261217-eggs2"):
        response.headers["Clear-Site-Data"] = '"cache"'
        response.headers["Cache-Control"] = "no-store"
        response.set_cookie("elf_meeting_assets", "20261217-eggs2", max_age=31536000,
                            secure=True, httponly=True, samesite="lax")
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # FastAPI's default 422 can echo submitted credentials in the input field.
    errors = [
        {key: error[key] for key in ("loc", "type", "msg")}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.get("/", tags=["System"])
def root():
    return {"message": "Welcome to Elf Village"}


@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "ok",
        "service": "elf-village",
        "version": "0.1.0"
    }


@app.get("/health/db", tags=["System"])
def database_health_check():
    try:
        with engine.connect() as connection:
            result = connection.execute(
                text("SELECT 1")
            ).scalar_one()

        return {
            "status": "ok",
            "database": "connected",
            "result": result
        }

    except SQLAlchemyError as exc:
        logger.error(
            "Database health check failed: %s",
            type(exc).__name__
        )

        raise HTTPException(
            status_code=503,
            detail="Database unavailable"
        ) from exc
