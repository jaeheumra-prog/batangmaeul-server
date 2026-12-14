"""Dedicated local entry point for the meeting experiment."""
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import BASE_DIR
from app.main import app
from app.routers.meeting_lab import router
from app.services.meeting_lab import settings

if (settings.app_env, settings.db_host, settings.db_port, settings.postgres_db) != (
        "meeting-lab", "127.0.0.1", 55473, "elf_meeting_lab"):
    raise RuntimeError("Start this experiment with the isolated meeting lab database")

app.include_router(router)


@app.get("/lab/sdk.js", include_in_schema=False)
def sdk():
    return FileResponse(BASE_DIR / ".lab/livekit-client.js", media_type="application/javascript")


app.mount("/lab", StaticFiles(directory=BASE_DIR / "meeting_lab", html=True), name="meeting-lab")
