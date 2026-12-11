import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.orm import Session

from app.models import Team
from conftest import account


pytestmark = pytest.mark.skipif(os.environ.get("ELF_TEST_POSTGRES") != "1", reason="local DB required")
TEAMS = "/api/v1/teams"


def test_team_membership_and_permissions(api):
    client, _ = api
    owner, guest, outsider = [account(client, name) for name in ("Owner", "Guest", "Outside")]
    assert client.get(TEAMS).status_code == 401
    assert client.post(TEAMS, headers=owner, json={"team_name": " "}).status_code == 422
    created = client.post(TEAMS, headers=owner, json={"team_name": "숲 마을", "member_name": "솔"})
    assert created.status_code == 201
    team = created.json()
    base = f"{TEAMS}/{team['team_id']}"
    assert client.get(TEAMS, headers=outsider).json() == []
    assert client.get(base + "/members", headers=outsider).status_code == 404
    assert client.post(base + "/invite", headers=outsider).status_code == 404

    def join(_):
        return client.post(TEAMS + "/join", headers=guest, json={"invite_code": team["invite_code"]})

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert all(r.status_code == 200 for r in pool.map(join, range(2)))
    roster = client.get(base + "/members", headers=guest).json()
    assert [m["member_name"] for m in roster] == ["솔", "Guest"]
    assert all(set(m) == {"member_id", "member_name"} for m in roster)
    assert client.get(TEAMS, headers=guest).json() == [
        {"team_id": team["team_id"], "team_name": "숲 마을", "my_member_id": roster[1]["member_id"], "is_owner": False}
    ]
    assert client.get(TEAMS, headers=owner).json()[0]["is_owner"] is True
    assert client.post(base + "/invite", headers=guest).status_code == 403
    rotated = client.post(base + "/invite", headers=owner)
    assert rotated.status_code == 200
    assert client.post(TEAMS + "/join", headers=outsider, json={"invite_code":team["invite_code"]}).status_code == 404
    invite = {"invite_code": rotated.json()["invite_code"]}
    assert client.post(TEAMS + "/join", headers=outsider, json=invite).status_code == 200

    second = client.post(TEAMS, headers=guest, json={"team_name": "두 번째 팀"}).json()
    assert len(client.get(TEAMS, headers=guest).json()) == 2
    other_roster = f"{TEAMS}/{second['team_id']}/members"
    assert client.get(other_roster, headers=owner).status_code == 404
    assert [m["member_name"] for m in client.get(other_roster, headers=guest).json()] == ["Guest"]


def test_invite_remains_valid_for_old_team(api):
    client, engine = api
    owner, guest = [account(client, name) for name in ("Owner", "Guest")]
    team = client.post(TEAMS, headers=owner, json={"team_name": "Test"}).json()
    with Session(engine) as session:
        stored = session.get(Team, team["team_id"])
        assert team["invite_code"] != stored.invite_code_hash
        stored.created_at = datetime.now(timezone.utc) - timedelta(days=365)
        session.commit()
    response = client.post(TEAMS + "/join", headers=guest, json={"invite_code": team["invite_code"]})
    assert response.status_code == 200
    assert client.get(TEAMS, headers=guest).json()[0]["team_id"] == team["team_id"]
