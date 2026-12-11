import hashlib
import os
from datetime import datetime, timedelta, timezone
from time import monotonic, sleep
from urllib.parse import quote
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import app
from app.models import Parcel
from app.services import parcel as storage
from app.tasks import parcel_cleanup


pytestmark = pytest.mark.skipif(os.environ.get("ELF_TEST_POSTGRES") != "1", reason="local DB required")


@pytest.fixture
def parcels(village, tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "ROOT", tmp_path / "parcels")
    return village


def headers(user):
    return {**user, "Content-Type": "application/octet-stream", "X-File-Name": quote("자료 1.txt"),
            "Idempotency-Key": str(uuid4())}


def test_delivery_access_and_retry(parcels):
    client, _, alice, bob, cara, team, lake, ids = parcels
    base = f"/api/v1/teams/{team['team_id']}/parcels"
    other = f"/api/v1/teams/{lake['team_id']}/parcels"
    destination = {"to_member_id": ids["Bob"]}
    auth = headers(alice)
    data = b"hello\x00world"
    result = client.post(base, params=destination, headers=auth, content=data)
    assert result.status_code == 201, result.text
    item = result.json()
    assert item["file_name"] == "자료 1.txt" and item["opened_at"] is None
    assert datetime.fromisoformat(item["expires_at"]) - datetime.fromisoformat(item["sent_at"]) == timedelta(days=7)
    assert item["sha256"] == hashlib.sha256(data).hexdigest()
    assert "storage_key" not in item
    again = client.post(base, params=destination, headers=auth, content=data)
    assert again.status_code == 200 and again.json() == item
    assert client.post(base, params=destination, headers=auth, content=b"different").status_code == 409
    assert client.get(base, headers=bob).json() == [item]
    assert client.get(base, headers=alice, params={"box": "sent"}).json() == [item]
    assert client.get(base, headers=cara).json() == []
    tail = f"/{item['parcel_id']}/download"
    for user in (cara, alice):
        assert client.get(base + tail, headers=user).status_code == 404
    assert client.get(other + tail, headers=bob).status_code == 404
    assert client.get(base + tail).status_code == 401
    received = client.get(base + tail, headers=bob)
    assert received.status_code == 200 and received.content == data
    assert quote(item["file_name"]) in received.headers["Content-Disposition"]
    opened = client.get(base, headers=bob).json()[0]["opened_at"]
    assert opened and client.get(base + tail, headers=bob).status_code == 200
    assert client.get(base, headers=bob).json()[0]["opened_at"] == opened
    wrong = client.get(other.replace("/parcels", "/members"), headers=bob).json()[0]["member_id"]
    assert client.post(base, params={"to_member_id": wrong}, headers=headers(alice), content=data).status_code == 404
    assert client.post(base, params=destination, headers={**headers(alice), "X-File-Name": "C%3A%5Ctmp%5Ca.txt"},
                       content=data).status_code == 422


def test_size_and_expiry_worker(parcels, monkeypatch):
    client, engine, alice, bob, _, team, _, ids = parcels
    base = f"/api/v1/teams/{team['team_id']}/parcels"
    url = base + f"?to_member_id={ids['Bob']}"
    chunk = b"a" * 1_048_576
    assert client.post(url, headers=headers(alice), content=iter([chunk] * 50 + [b"!"])).status_code == 413
    assert not list(storage.ROOT.iterdir())
    assert client.get(base, headers=bob).json() == []
    result = client.post(url, headers=headers(alice), content=iter([chunk] * 50))
    assert result.status_code == 201, result.text
    assert result.json()["file_size"] == 52_428_800
    identifier = result.json()["parcel_id"]
    with Session(engine) as db:
        row = db.get(Parcel, identifier)
        path = storage.path_for(row)
        assert path.stat().st_size == 52_428_800
        row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
    assert client.get(base + f"/{identifier}/download", headers=bob).status_code == 404
    assert client.get(base, headers=bob).json() == []

    def isolated_sweep():
        with Session(engine) as db:
            return storage.purge_expired(db)

    monkeypatch.setattr(parcel_cleanup, "sweep", isolated_sweep)
    with TestClient(app):
        deadline = monotonic() + 5
        while path.exists() and monotonic() < deadline:
            sleep(0.02)
    assert not path.exists()
    with Session(engine) as db:
        assert db.scalars(select(Parcel)).all() == []
