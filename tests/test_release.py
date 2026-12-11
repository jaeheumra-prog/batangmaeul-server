import os

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User
from conftest import account


@pytest.mark.skipif(os.environ.get("ELF_TEST_POSTGRES") != "1", reason="local DB required")
def test_admin_release_queue(api):
    client, engine = api
    headers = account(client, "operator")
    path = "/api/v1/admin/windows-release"
    assert client.get(path).status_code == 401
    assert client.get(path, headers=headers).status_code == 403
    assert client.post(path, headers=headers).status_code == 403
    with Session(engine) as db:
        db.scalar(select(User).where(User.username == "operator")).is_admin = True
        db.commit()
    job = client.post(path, headers=headers).json()
    assert job["status"] == "queued" and client.post(path, headers=headers).json() == job
    update = dict(job, source_commit="a"*40, version="v0.1.3", status="building")
    assert client.put(path, headers=headers, json=update).status_code == 200
    assert client.put(path, headers=headers, json=dict(update, source_commit="b"*40)).status_code == 409
    assert client.put(path, headers=headers, json=dict(update, status="published")).status_code == 200
    assert client.post(path, headers=headers).json()["request_id"] == job["request_id"] + 1
    assert client.put(path, headers=headers, json=update).status_code == 409
