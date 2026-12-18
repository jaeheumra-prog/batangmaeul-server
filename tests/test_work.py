import os
from datetime import datetime, timezone, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import update

from app.models.work import WorkSession

pytestmark = pytest.mark.skipif(os.environ.get("ELF_TEST_POSTGRES") != "1", reason="local DB required")


def test_work_handoff_and_history(village):
    client, engine, alice, bob, cara, forest, lake, ids = village
    team = f"/api/v1/teams/{forest['team_id']}"
    base = team + "/work"
    body = dict(title="회의창 구현", criteria="좁은 창 확인", assignee=ids["Alice"], room=True, request_id=str(uuid4()))
    item = client.post(base, headers=bob, json=body).json()
    assert client.post(base, headers=bob, json=body).json()["id"] == item["id"]
    path = base + "/" + str(item["id"])
    def act(user, action, status=200, **params):
        r = client.post(path, headers=user, json=dict(version=item["version"], action=action, **params))
        assert r.status_code == status, r.text
        if status == 200:
            item.update(r.json())
    act(alice,"start")
    act(bob,"start")
    assert len(client.get(base,headers=alice).json()["active"]) == 2
    act(alice,"help",note="버튼 위치")
    snap = client.get(team+"/state",headers=bob).json()
    assert snap["members"][0]["work_title"] == body["title"] and snap["members"][0]["work_room"]
    with engine.begin() as conn:
        conn.execute(update(WorkSession).values(started=datetime.now(timezone.utc)-timedelta(hours=2)))
    act(alice,"review",reviewer=ids["Bob"],link="https://example.org/review",note="확인 부탁")
    assert client.get(team+"/mail",headers=bob).json()[0]["body_text"].startswith("작업 보드 검토 요청")
    board = client.get(base,headers=alice).json()
    assert not board["active"] and sum(board["days"].values()) >= 7199 and board["attendance"]
    act(alice,"done",403)
    act(bob,"return",note="간격 수정")
    act(alice,"note",note="간격 수정 완료")
    act(alice,"review",reviewer=ids["Bob"])
    act(bob,"done",note="검토 완료")
    assert item["phase"] == "done"
    assert client.get(f"/api/v1/teams/{lake['team_id']}/work",headers=alice).status_code == 404
    assert client.post(f"/api/v1/teams/{lake['team_id']}/work/{item['id']}",headers=cara,json=dict(version=1,action="start")).status_code == 404
