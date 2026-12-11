import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier

import jwt
import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config import settings
from app.models import User
from conftest import run_alembic


pytestmark = pytest.mark.skipif(os.environ.get("ELF_TEST_POSTGRES") != "1", reason="local DB required")
REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
ME = "/api/v1/users/me"
PASSWORD = "a disposable test passphrase"


def test_account_flow(api):
    client, engine = api
    data = {"username": "ForestElf", "password": PASSWORD}
    created = client.post(REGISTER, json={**data, "is_admin": True})
    assert created.status_code == 201
    profile = created.json()
    assert set(profile) == {"user_id", "username", "created_at"}
    assert profile["username"] == "ForestElf"
    data["username"] = "forestELF"
    assert client.post(REGISTER, json=data).status_code == 409
    for username, password in [("unknown", PASSWORD), ("forestelf", PASSWORD.upper())]:
        result = client.post(LOGIN, json={"username": username, "password": password})
        assert result.status_code == 401 and result.json()["detail"] == "invalid_credentials"
    login = client.post(LOGIN, json=data)
    assert login.status_code == 200
    token = login.json()
    assert token["token_type"] == "bearer" and token["expires_in"] == 60 * settings.access_token_minutes
    headers = {"Authorization": "Bearer " + token["access_token"]}
    me = client.get(ME, headers=headers)
    assert me.status_code == 200 and me.json() == profile
    assert client.get("/api/v1/admin/me", headers=headers).status_code == 403
    with Session(engine) as session:
        user = session.get(User, profile["user_id"])
        assert user.password_hash.startswith("$argon2id$") and PASSWORD not in user.password_hash
        user.is_admin = True
        session.commit()
        admin = client.get("/api/v1/admin/me", headers=headers)
        assert admin.status_code == 200 and admin.json() == profile
        user.is_active = False
        session.commit()
    assert client.get(ME, headers=headers).status_code == 401
    assert client.get("/api/v1/admin/me", headers=headers).status_code == 401
    assert client.post(LOGIN, json=data).status_code == 401


def test_invalid_input_and_sessions(api):
    client, _ = api
    for endpoint in (REGISTER, LOGIN):
        assert client.post(endpoint, json={"username": "Elf", "password": ""}).status_code == 422
    for body in [{"username": "", "password": "xT7#probe"}, {"username": "bad name", "password": PASSWORD}]:
        result = client.post(REGISTER, json=body)
        assert result.status_code == 422 and body["password"] not in result.text
    now = datetime.now(timezone.utc)
    claims = {"sub": "1", "iss": "elf-village", "iat": now - timedelta(hours=1), "exp": now - timedelta(seconds=1)}
    secret = settings.jwt_secret.get_secret_value()
    expired = jwt.encode(claims, secret, algorithm="HS256")
    claims["exp"] = now + timedelta(minutes=5)
    other_signature = jwt.encode(claims, "independent-test-key".ljust(32, "0"), algorithm="HS256")
    for headers in [{}, {"Authorization": "Bearer " + expired}, {"Authorization": "Bearer " + other_signature}]:
        result = client.get(ME, headers=headers)
        assert result.status_code == 401 and result.json() == {"detail": "invalid_token"}


@pytest.mark.parametrize("password", ["가", "비" * 256])
def test_password_lengths(api, password):
    client, _ = api
    body = {"username": "LengthTest", "password": password}
    assert client.post(REGISTER, json=body).status_code == 201
    assert client.post(LOGIN, json=body).status_code == 200
    assert client.post(LOGIN, json={**body, "password": password + "!"}).status_code == 401


def test_simultaneous_registrations(api):
    client, engine = api
    start = Barrier(2)

    def register(username):
        start.wait(timeout=10)
        return client.post(REGISTER, json={"username": username, "password": PASSWORD}).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(register, ["Elf", "eLF"])) == [201, 409]
    with Session(engine) as session:
        assert len(session.scalars(select(User)).all()) == 1


def test_existing_case_collision_preserves_accounts(test_db):
    name, engine = test_db
    run_alembic(name, "upgrade", "0001")
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO tblusers (username, password_hash) VALUES ('Elf','fixture'), ('elf','fixture')"))
    assert run_alembic(name, "upgrade", "head", check=False).returncode != 0
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT version_num FROM alembic_version")) == "0001"
        assert conn.scalar(text("SELECT count(*) FROM tblusers")) == 2
