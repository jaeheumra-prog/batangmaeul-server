import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Mail
from conftest import TEAMS


pytestmark = pytest.mark.skipif(os.environ.get("ELF_TEST_POSTGRES") != "1", reason="local DB required")


def test_private_mail_and_receipts(village):
    client, _, alice, bob, cara, forest, lake, ids = village
    path = f"{TEAMS}/{forest['team_id']}/mail"
    other = f"{TEAMS}/{lake['team_id']}/mail"
    body = {"client_request_id": str(uuid4()), "to_member_id": ids["Bob"], "mail_kind": "note", "body_text": "회의 끝!"}
    assert client.post(path, json=body).status_code == 401
    with ThreadPoolExecutor(max_workers=2) as pool:
        sends = list(pool.map(lambda _: client.post(path, headers=alice, json=body), range(2)))
    assert sorted(r.status_code for r in sends) == [200, 201]
    first = sends[0].json()
    assert first == sends[1].json() and first["read_at"] is None
    assert first["from_member_id"] == ids["Alice"]
    assert client.post(path, headers=alice, json={**body, "body_text": "다른 내용"}).status_code == 409
    card = {**body, "client_request_id": str(uuid4()), "body_text": "봄" * 100, "mail_kind": "card"}
    sent = client.post(path, headers=alice, json=card)
    assert sent.status_code == 201
    second = sent.json()
    assert client.get(path, headers=bob, params={"limit": 1}).json() == [second]
    assert client.get(path, headers=bob, params={"before_id": second["mail_id"]}).json() == [first]
    assert client.get(path, headers=alice, params={"box": "sent"}).json() == [second, first]
    assert client.get(path, headers=cara).json() == []
    assert client.get(other, headers=bob).json() == []
    assert client.get(other, headers=alice).status_code == 404
    read_path = path + f"/{first['mail_id']}/read"
    for headers in (alice, cara):
        assert client.put(read_path, headers=headers).status_code == 404
    assert client.put(other + f"/{first['mail_id']}/read", headers=bob).status_code == 404
    with ThreadPoolExecutor(max_workers=2) as pool:
        reads = list(pool.map(lambda _: client.put(read_path, headers=bob), range(2)))
    assert all(r.status_code == 200 for r in reads)
    received = reads[0].json()
    assert received["read_at"] and received == reads[1].json()
    assert client.get(path, headers=alice, params={"box": "sent"}).json() == [second, received]


def test_recipient_scope_and_message_validation(village):
    client, engine, alice, bob, _, forest, lake, ids = village
    base = f"{TEAMS}/{forest['team_id']}/mail"
    lake_member = client.get(f"{TEAMS}/{lake['team_id']}/members", headers=bob).json()[0]["member_id"]
    body = {"client_request_id": str(uuid4()), "to_member_id": lake_member, "mail_kind": "card", "body_text": "안녕"}
    assert client.post(base, headers=alice, json=body).status_code == 404
    for invalid in [{"body_text": "한" * 101}, {"body_text": " "}, {"mail_kind": "unknown"}, {"from_member_id": ids["Bob"]}]:
        assert client.post(base, headers=alice, json={**body, **invalid}).status_code == 422
    with Session(engine) as db:
        db.add(Mail(team_id=forest["team_id"], from_member_id=ids["Alice"], to_member_id=lake_member,
                    client_request_id=uuid4(), mail_kind="card", body_text="안녕"))
        with pytest.raises(IntegrityError) as rejected:
            db.commit()
        assert rejected.value.orig.diag.constraint_name == "fk_mail_recipient_team"
