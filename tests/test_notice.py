import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import NoticeCheck


pytestmark = pytest.mark.skipif(os.environ.get("ELF_TEST_POSTGRES") != "1", reason="local DB required")


def test_retry_acknowledgement_and_team_scope(village):
    client, engine, alice, bob, cara, forest, lake, ids = village
    path = f"/api/v1/teams/{forest['team_id']}/notices"
    other = f"/api/v1/teams/{lake['team_id']}/notices"
    body = {"body_text": "내일 회의", "client_request_id": str(uuid4())}
    assert client.get(path).status_code == 401
    assert client.post(path, headers=alice, json={**body, "body_text": " "}).status_code == 422
    with ThreadPoolExecutor(max_workers=2) as pool:
        posts = list(pool.map(lambda _: client.post(path, headers=alice, json=body), range(2)))
    assert sorted(p.status_code for p in posts) == [200, 201]
    first = posts[0].json()
    assert first == posts[1].json() and first["author_id"] == ids["Alice"]
    assert client.post(path, headers=alice, json={**body, "body_text": "다른 공지"}).status_code == 409
    assert first["my_checked_at"] and first["check_count"] == 1
    assert client.get(path, headers=bob).json() == [{**first, "my_checked_at": None}]
    endpoint = f"{path}/{first['notice_id']}/check"
    with ThreadPoolExecutor(max_workers=2) as pool:
        checks = list(pool.map(lambda _: client.put(endpoint, headers=bob), range(2)))
    assert all(r.status_code == 200 for r in checks) and checks[0].json() == checks[1].json()
    assert checks[0].json()["member_id"] == ids["Bob"]
    assert client.get(path, headers=bob).json()[0]["my_checked_at"] == checks[0].json()["checked_at"]
    view = client.get(path, headers=cara).json()[0]
    assert view["my_checked_at"] is None and view["check_count"] == 2
    assert client.put(endpoint, headers=cara).status_code == 200
    assert client.get(path, headers=alice).json()[0]["check_count"] == 3
    assert client.get(other, headers=alice).status_code == 404
    assert client.get(other, headers=bob).json() == []
    assert client.put(f"{other}/{first['notice_id']}/check", headers=bob).status_code == 404
    with Session(engine) as db:
        db.add(NoticeCheck(team_id=lake["team_id"], notice_id=first["notice_id"], member_id=ids["Bob"]))
        with pytest.raises(IntegrityError):
            db.commit()
