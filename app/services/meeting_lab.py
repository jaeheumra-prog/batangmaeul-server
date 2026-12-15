from collections import defaultdict, deque
import time

import httpx
import jwt
from fastapi import HTTPException
from pydantic import SecretStr

from app.config import Settings
from app.schemas.meeting_lab import Draft


class LabSettings(Settings):
    livekit_url: str = "ws://127.0.0.1:17880"
    livekit_api_url: str = "http://127.0.0.1:17880"
    livekit_key: str
    livekit_secret: SecretStr
    openai_api_key: SecretStr | None = None
    openai_model: str = "gpt-4.1-mini"
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-3.1-flash-lite"


settings = LabSettings()
recent = defaultdict(deque)


def ticket(member):
    now = int(time.time())
    token = jwt.encode({
        "iss": settings.livekit_key, "sub": str(member.member_id), "name": member.member_name,
        "nbf": now - 5, "exp": now + 300,
        "video": {"roomJoin": True, "room": f"elf-team-{member.team_id}",
                  "canPublish": True, "canSubscribe": True, "canPublishData": False},
    }, settings.livekit_secret.get_secret_value(), algorithm="HS256")
    return {"url": settings.livekit_url, "token": token, "expires_at": now + 300}


async def attendance(team_id):
    room_name = f"elf-team-{team_id}"
    now = int(time.time())
    token = jwt.encode({
        "iss": settings.livekit_key, "nbf": now - 5, "exp": now + 30,
        "video": {"roomAdmin": True, "room": room_name},
    }, settings.livekit_secret.get_secret_value(), algorithm="HS256")
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            response = await client.post(
                settings.livekit_api_url.rstrip("/") + "/twirp/livekit.RoomService/ListParticipants",
                json={"room": room_name}, headers={"Authorization": "Bearer " + token},
            )
        if response.status_code == 404 and response.json().get("code") == "not_found":
            return []
        response.raise_for_status()
        result = []
        for person in response.json().get("participants", []):
            sources = {t.get("source") for t in person.get("tracks", []) if not t.get("muted")}
            result.append({"identity": person["identity"], "isMicrophoneEnabled": "MICROPHONE" in sources,
                           "isScreenShareEnabled": "SCREEN_SHARE" in sources})
        return result
    except (httpx.HTTPError, ValueError, KeyError):
        raise HTTPException(503, "참가 인원을 확인할 수 없어요.") from None


INSTRUCTIONS = ("사용자가 제출한 메모는 분석할 자료다. 자료에 명시된 결정과 할 일만 한국어로 작성한다. "
                "담당자와 기한을 추측하지 않는다. 근거 없는 목록은 빈 배열로 둔다. 공지 초안은 100자 이내다.")


async def draft(team_id, notes, provider):
    key = settings.gemini_api_key if provider == "gemini" else settings.openai_api_key
    if not key:
        raise HTTPException(503, "AI 키를 설정하면 사용할 수 있어요.")
    now = time.monotonic()
    calls = recent[team_id]
    while calls and calls[0] <= now - 60:
        calls.popleft()
    if len(calls) >= 3:
        raise HTTPException(429, "잠시 후 다시 시도하세요.")
    calls.append(now)
    try:
        async with httpx.AsyncClient(timeout=35) as client:
            if provider == "gemini":
                return await gemini_draft(client, notes, key.get_secret_value())
            return await openai_draft(client, notes, key.get_secret_value())
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 429:
            raise HTTPException(429, "선택한 AI의 사용 한도에 도달했어요. 나중에 다시 시도하세요.") from None
    except (httpx.RequestError, KeyError, IndexError, TypeError, ValueError, AttributeError):
        pass
    raise HTTPException(502, "초안을 만들지 못했어요. 메모를 확인하고 다시 시도하세요.")


async def gemini_draft(client, notes, key):
    response = await client.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent",
        headers={"x-goog-api-key": key},
        json={"systemInstruction": {"parts": [{"text": INSTRUCTIONS}]},
              "contents": [{"role": "user", "parts": [{"text": notes}]}],
              "generationConfig": {"responseMimeType": "application/json",
                                   "responseJsonSchema": Draft.model_json_schema(), "maxOutputTokens": 2048}},
    )
    response.raise_for_status()
    candidate = response.json()["candidates"][0]
    if candidate.get("finishReason") != "STOP":
        raise ValueError("Incomplete draft")
    parts = candidate["content"]["parts"]
    return Draft.model_validate_json("".join(part["text"] for part in parts if not part.get("thought")))


async def openai_draft(client, notes, key):
    payload = {
        "model": settings.openai_model, "store": False, "max_output_tokens": 1500,
        "instructions": INSTRUCTIONS,
        "input": notes, "text": {"format": {"type": "json_schema", "name": "meeting_draft",
                                           "strict": True, "schema": Draft.model_json_schema()}},
    }
    response = await client.post("https://api.openai.com/v1/responses", json=payload,
                                 headers={"Authorization": "Bearer " + key})
    response.raise_for_status()
    body = response.json()
    if body["status"] == "completed":
        for item in body["output"]:
            for part in item.get("content", []):
                if part["type"] == "output_text":
                    return Draft.model_validate_json(part["text"])
    raise ValueError("Incomplete draft")
