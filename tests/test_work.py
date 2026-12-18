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


def test_card_and_personal_note_lifecycle(village):
    client, engine, alice, bob, cara, forest, _, ids = village
    base = f"/api/v1/teams/{forest['team_id']}/work"
    task = client.post(base, headers=alice, json=dict(title="발표", room=True, assignee=ids["Bob"],
                                                      request_id=str(uuid4()))).json()
    path = f"{base}/{task['id']}"
    def act(user, action, status=200, **fields):
        response = client.post(path, headers=user, json=dict(version=task["version"], action=action, **fields))
        assert response.status_code == status, response.text
        if status == 200:
            task.update(response.json())
    def board():
        return client.get(base, headers=cara).json()
    act(bob, "start")
    act(cara, "start")
    act(cara, "note", note="자막 점검")
    note, automatic, *_ = board()["logs"]
    assert note["note_state"] == "open"
    act(bob, "note_done", 403, log_id=note["id"])
    act(cara, "note_cancel", 404, log_id=automatic["id"])
    act(cara, "note_done", log_id=note["id"])
    assert board()["logs"][0]["note_state"] == "done"
    act(cara, "note_cancel", log_id=note["id"])
    assert all(log["id"] != note["id"] for log in board()["logs"])
    act(cara, "cancel", 403)
    with engine.begin() as conn:
        conn.execute(update(WorkSession).values(started=datetime.now(timezone.utc)-timedelta(minutes=15)))
    act(alice, "cancel")
    state = board()
    assert not state["items"] and not state["logs"] and not state["active"]
    assert sum(state["days"].values()) >= 900
    act(bob, "start", 404)
