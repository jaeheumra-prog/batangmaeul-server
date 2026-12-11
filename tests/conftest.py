import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import get_db
from app.main import app

import pytest
from sqlalchemy import create_engine

from app.config import settings


ROOT = Path(__file__).resolve().parents[1]
@pytest.fixture
def test_db():
    url = settings.database_url
    if url.host not in {"localhost", "127.0.0.1", "::1"}:
        pytest.fail("Integration tests require local PostgreSQL")
    name = "elf_test_" + uuid4().hex
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    engine = create_engine(url.set(database=name))
    try:
        with admin.connect() as conn:
            conn.exec_driver_sql(f'CREATE DATABASE "{name}"')
            try:
                yield name, engine
            finally:
                engine.dispose()
                conn.exec_driver_sql(f'DROP DATABASE "{name}"')
    finally:
        admin.dispose()


def run_alembic(name, *args, check=True):
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args], cwd=ROOT,
        env={**os.environ, "POSTGRES_DB": name}, check=check,
    )


@pytest.fixture
def api(test_db):
    name, engine = test_db
    run_alembic(name, "upgrade", "head")

    def db():
        with Session(engine, expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_db] = db
    try:
        with TestClient(app) as client:
            yield client, engine
    finally:
        app.dependency_overrides.pop(get_db)


def account(client, name):
    body = {"username": name, "password": "local test passphrase only"}
    assert client.post("/api/v1/auth/register", json=body).status_code == 201
    token = client.post("/api/v1/auth/login", json=body).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


TEAMS = "/api/v1/teams"


@pytest.fixture
def village(api):
    client, engine = api
    alice, bob, cara = [account(client, name) for name in ("Alice", "Bob", "Cara")]
    forest = client.post(TEAMS, headers=alice, json={"team_name": "Forest"}).json()
    lake = client.post(TEAMS, headers=bob, json={"team_name": "Lake"}).json()
    for headers in (bob, cara):
        response = client.post(TEAMS + "/join", headers=headers, json={"invite_code": forest["invite_code"]})
        assert response.status_code == 200
    base = f"{TEAMS}/{forest['team_id']}"
    ids = {m["member_name"]: m["member_id"] for m in client.get(base + "/members", headers=alice).json()}
    return client, engine, alice, bob, cara, forest, lake, ids


@pytest.fixture(autouse=True)
def isolate_parcel_worker(monkeypatch):
    # Tests that start the app must never run retention jobs on the developer DB.
    from app.tasks import parcel_cleanup

    monkeypatch.setattr(parcel_cleanup, "sweep", lambda: 0)
