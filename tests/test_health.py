from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.main import app, engine


def test_root():
    with TestClient(app) as client:
        response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Welcome to Elf Village"}


def test_health():
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"service": "elf-village", "version": "0.1.0", "status": "ok"}


def test_database_unavailable(caplog):
    error = OperationalError(None, None, RuntimeError("private diagnostic"))
    with patch.object(engine, "connect", side_effect=error), TestClient(app) as client:
        response = client.get("/health/db")
    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
    assert "private diagnostic" not in caplog.text
