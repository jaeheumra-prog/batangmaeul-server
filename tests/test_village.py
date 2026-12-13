import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import Member
from conftest import account

pytestmark = pytest.mark.skipif(os.environ.get("ELF_TEST_POSTGRES") != "1", reason="local DB required")


def test_village_state_and_permissions(village, tmp_path, monkeypatch):
    from app.services import parcel
    monkeypatch.setattr(parcel, 'ROOT', tmp_path / 'parcels')
    client, engine, alice, bob, cara, forest, lake, ids = village
    base = f"/api/v1/teams/{forest['team_id']}"
    state = lambda auth: client.get(base + "/state", headers=auth).json()
    until = (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()
    assert client.put(base + "/members/me/status", headers=alice, json={"status_code":"read","status_until":until}).is_success
    assert client.put(base + "/members/me/focus", headers=alice, json={"on":True}).is_success
    snap = state(bob)
    assert snap["my_id"] == ids["Bob"] and snap["team"]["size"] == 5
    assert snap["members"][0]["focus_mode"] and snap["members"][0]["status"] == "read"
    assert datetime.fromisoformat(snap["members"][0]["status_until"]) == datetime.fromisoformat(until)
    assert [m["slot"] for m in snap["members"]] == [0,1,2]
    assert client.get(f"/api/v1/teams/{lake['team_id']}/state", headers=alice).status_code == 404
    assert client.get(base + "/state").status_code == 401

    assert client.post(base + "/mail", headers=alice, json={"client_request_id":str(uuid4()),
                       "to_member_id":ids["Bob"],"mail_kind":"note","body_text":"private"}).is_success
    assert state(bob)["my_mail"][0]["text"] == "private"
    assert not state(cara)["my_mail"] and state(cara)["members"][1]["unread"] == 1
    assert client.post(base + "/parcels", params={"to_member_id":ids["Bob"]}, headers={**alice,
        "Content-Type":"application/octet-stream","X-File-Name":"secret.bin","Idempotency-Key":str(uuid4())}, content=b"test").is_success
    assert state(cara)["parcels"][0]["file_name"] == "" and state(bob)["parcels"][0]["file_name"] == "secret.bin"

    notice = {"body_text":"공지","client_request_id":str(uuid4())}
    assert client.post(base + "/notices", headers=alice,json=notice).is_success
    assert state(bob)["notices"][0]["checked_by"] == [ids["Alice"]]
    assert client.post(base + "/notices",headers=alice,json={**notice,"body_text":"가"*101}).status_code == 422
    schedule = {"request_id":str(uuid4()),"kind":"meeting","duration_min":30,"title":"회의","start_at":until}
    first = client.post(base + "/schedules",headers=bob,json=schedule)
    assert first.is_success and first.json() == client.post(base+"/schedules",headers=bob,json=schedule).json()
    assert len(state(alice)["schedules"]) == 1

    progress = {"seconds":60,"meeting_seconds":20,"all_seconds":10,"max_members":2,"started_at":until}
    assert client.put(base+"/together",headers=bob,json=progress).status_code == 409
    assert client.put(base+"/together",headers=alice,json=progress).is_success
    bulb = {"kind":"normal","member_count":2,"slot_start":until}
    for _ in range(2):
        assert client.post(base+"/bulbs",headers=alice,json=bulb).is_success
    assert len(state(bob)["bulbs"]) == 1 and state(bob)["together"]["seconds"] == 60
    with Session(engine) as db:
        db.execute(update(Member).where(Member.member_id == ids["Alice"]).values(last_seen=datetime.now(timezone.utc)-timedelta(seconds=121)))
        db.commit()
    assert client.put(base+"/members/me/seen",headers=bob).is_success
    assert client.put(base+"/together",headers=bob,json=progress).is_success


def test_member_look(village):
    client, _, alice, bob, _, forest, lake, ids = village
    base = f"/api/v1/teams/{forest['team_id']}"
    path = base + "/members/me/look"

    def looks():
        members = client.get(base + "/state", headers=bob).json()["members"]
        return {m["id"]: (m["elf_kind"], m["elf_color"]) for m in members}

    assert set(looks().values()) == {(None, None)}
    for kind, color in [("hood", 0), ("stripe", 3), ("santa", 7)]:
        selection = {"elf_kind": kind, "elf_color": color}
        assert client.put(path, headers=alice, json=selection).status_code == 200
        assert looks()[ids["Alice"]] == (kind, color)
    for invalid in [
        {"elf_kind": "unknown"}, {"elf_kind": " hood "}, {"elf_kind": None},
        {"elf_color": -1}, {"elf_color": 8}, {"elf_color": True}, {"elf_color": "1"},
        {"elf_color": 1.0}, {"elf_color": None}, {"member_id": ids["Bob"]},
    ]:
        assert client.put(path, headers=alice, json=selection | invalid).status_code == 422
    for field in selection:
        assert client.put(path, headers=alice, json={field: selection[field]}).status_code == 422
    assert looks()[ids["Bob"]] == (None, None)
    assert client.put(path, headers=bob, json=selection).status_code == 200
    assert looks()[ids["Alice"]] == looks()[ids["Bob"]] == ("santa", 7)
    assert client.put(path, json=selection).status_code == 401
    other = f"/api/v1/teams/{lake['team_id']}"
    assert client.put(other + "/members/me/look", headers=alice, json=selection).status_code == 404
    own = client.get(other + "/state", headers=bob).json()["members"][0]
    assert own["elf_kind"] is None and own["elf_color"] is None


def test_capacity_join_retries(api):
    client, _ = api
    a,b,c = [account(client,n) for n in ("one","two","three")]
    team = client.post("/api/v1/teams", headers=a, json={"team_name":"pair","size":2}).json()
    for who, expected in ((b,200),(b,200),(c,409)):
        assert client.post("/api/v1/teams/join",headers=who,json={"invite_code":team["invite_code"]}).status_code == expected
