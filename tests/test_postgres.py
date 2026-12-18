import os
from conftest import run_alembic

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import main
from app.models import User


pytestmark = pytest.mark.skipif(
    os.environ.get("ELF_TEST_POSTGRES") != "1", reason="requires local PostgreSQL with CREATEDB"
)


def test_migration_and_db_health(test_db, monkeypatch):
    name, engine = test_db

    run_alembic(name, "upgrade", "head")
    run_alembic(name, "check")
    assert set(inspect(engine).get_table_names()) == {
        "alembic_version", "tblusers", "tblteams", "tblmembers", "tblstatus_types", "tblmail",
        "tblparcels", "tblnotices", "tblnotice_checks", "tblschedules", "tblbulbs", "tbltogether", "windows_release",
        "work_items", "work_logs", "work_sessions", "work_attendance", "personal_todos",
    }
    monkeypatch.setattr(main, "engine", engine)
    with TestClient(main.app) as client:
        response = client.get("/health/db")
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "database": "connected", "result": 1}
    with Session(engine) as session:
        user = User(username="integration", password_hash="fixture-digest")
        session.add(user)
        session.commit()
        assert user.user_id > 0 and user.is_active and user.created_at.utcoffset() is not None
        session.add(User(username=user.username, password_hash="fixture-digest"))
        with pytest.raises(IntegrityError) as duplicate:
            session.commit()
        assert duplicate.value.orig.sqlstate == "23505"
    run_alembic(name, "downgrade", "base")
    assert not inspect(engine).has_table("tblusers")
    run_alembic(name, "upgrade", "head")
    assert inspect(engine).has_table("tblusers")
