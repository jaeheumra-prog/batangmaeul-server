"""Production API and same-origin Windows meeting panel."""
from fastapi.staticfiles import StaticFiles

from app.config import BASE_DIR
from app.main import app
from app.routers.meeting_lab import router
from app.services.meeting_lab import settings

if settings.app_env != "production" or not settings.livekit_url.startswith("wss://"):
    raise RuntimeError("Production meetings require a secure LiveKit endpoint")

app.include_router(router)
app.mount("/meeting", StaticFiles(directory=BASE_DIR / "meeting_lab", html=True), name="meeting")
