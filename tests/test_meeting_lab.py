import json
import jwt
import httpx

import pytest
from app.config import settings

if settings.app_env != "meeting-lab":
    pytest.skip("Use the isolated meeting lab configuration", allow_module_level=True)

from app.meeting_lab import app
from app.services import meeting_lab as lab
from pydantic import SecretStr


def test_team_meeting(village, monkeypatch):
    client, _, alice, bob, cara, forest, lake, ids = village
    team = f"/api/v1/teams/{forest['team_id']}"
    private = f"/api/v1/teams/{lake['team_id']}"
    assert client.get(team + "/rtc/attendance").status_code == 401
    assert client.get(private + "/rtc/attendance", headers=cara).status_code == 404
    assert client.post(team + "/rtc/token").status_code == 401
    assert client.post(private + "/rtc/token", headers=cara).status_code == 404
    issued = client.post(team + "/rtc/token", headers=alice)
    assert issued.headers["cache-control"] == "no-store"
    claims = jwt.decode(issued.json()["token"], lab.settings.livekit_secret.get_secret_value(), algorithms=["HS256"])
    assert claims["sub"] == str(ids["Alice"])
    assert claims["video"]["room"] == f"elf-team-{forest['team_id']}"
    link = {"meeting_url": "https://example.org/team"}
    assert client.put(team + "/meeting-link", json=link, headers=bob).status_code == 403
    assert client.put(team + "/meeting-link", json={"meeting_url":"file:///x"}, headers=alice).status_code == 422
    assert client.put(team + "/meeting-link", json=link, headers=alice).status_code == 200
    assert client.get(team + "/state", headers=bob).json()["team"]["meeting_url"] == link["meeting_url"]
    path = team + "/ai/meeting-draft"
    memo = {"notes":"금요일에 발표 리허설"}
    assert client.post(private + "/ai/meeting-draft", headers=cara, json=memo).status_code == 404
    monkeypatch.setattr(lab.settings, "openai_api_key", None)
    monkeypatch.setattr(lab.settings, "gemini_api_key", None)
    assert client.get(team + "/meeting-features", headers=alice).json()["providers"] == {"gemini": False, "openai": False}
    assert client.post(path, headers=alice, json=memo).status_code == 503
    monkeypatch.setattr(lab.settings, "openai_api_key", SecretStr("offline-test"))
    assert client.get(team + "/meeting-features", headers=alice).json()["providers"] == {"gemini": False, "openai": True}
    assert client.post(path, headers=alice, json={**memo, "provider": "gemini"}).status_code == 503
    sample = dict(summary="리허설", decisions=[], action_items=["발표 연습"], notice_draft="금요일 리허설")
    async def provider(self, url, *, headers, json):
        assert url == "https://api.openai.com/v1/responses" and json["store"] is False
        assert json["input"] == memo["notes"] and json["text"]["format"]["strict"]
        return httpx.Response(200, request=httpx.Request("POST",url), json={"status":"completed",
            "output":[{"content":[{"type":"output_text","text":serialize(sample)}]}]})
    serialize = json.dumps
    monkeypatch.setattr(httpx.AsyncClient, "post", provider)
    assert client.post(path, headers=alice, json=memo).json() == sample
    assert not client.get(team + "/state", headers=bob).json()["notices"]
    sample["notice_draft"] = "x"*101
    assert client.post(path, headers=alice, json=memo).status_code == 502
    assert client.post(path, headers=alice, json=memo).status_code == 502
    assert client.post(path, headers=bob, json=memo).status_code == 429


def test_gemini_draft(village, monkeypatch):
    client, _, alice, _, _, forest, *_ = village
    base = f"/api/v1/teams/{forest['team_id']}"
    monkeypatch.setattr(lab.settings, "gemini_api_key", SecretStr("test-key"))
    monkeypatch.setattr(lab, "recent", lab.defaultdict(lab.deque))
    draft = {"summary": "회의", "decisions": [], "action_items": [], "notice_draft": "회의"}
    contents = json.dumps(draft)
    status = 200
    async def upstream(self, url, *, headers, json):
        assert url.endswith("/models/gemini-3.1-flash-lite:generateContent")
        assert headers == {"x-goog-api-key": "test-key"}
        assert json["contents"][0]["parts"] == [{"text": "회의"}]
        return httpx.Response(status, request=httpx.Request("POST", url), json={"candidates": [
            {"finishReason": "STOP", "content": {"parts": [{"text": contents}]}}]})
    monkeypatch.setattr(httpx.AsyncClient, "post", upstream)
    path = base + "/ai/meeting-draft"
    memo = {"notes": "회의", "provider": "gemini"}
    assert client.post(path, headers=alice, json={**memo, "provider": "other"}).status_code == 422
    assert client.post(path, headers=alice, json=memo).json() == draft
    contents = "{}"
    assert client.post(path, headers=alice, json=memo).status_code == 502
    status = 429
    assert client.post(path, headers=alice, json=memo).status_code == 429
