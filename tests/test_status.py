import json
import os
import socket
from threading import Thread
from time import monotonic, sleep

import pytest
import uvicorn
from sqlalchemy import update
from sqlalchemy.orm import Session, sessionmaker
from websockets.exceptions import ConnectionClosed, InvalidStatus
from websockets.sync.client import connect

from app.main import app
from app.models import User
from app.routers.status import session_factory
from conftest import account


pytestmark = pytest.mark.skipif(os.environ.get("ELF_TEST_POSTGRES") != "1", reason="local DB required")
TEAMS = "/api/v1/teams"


@pytest.fixture
def live_api(api):
    client, engine = api
    factory = sessionmaker(engine)
    app.dependency_overrides[session_factory] = lambda: factory
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, ws="websockets-sansio", log_level="warning"))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = monotonic() + 5
            while not server.started:
                if not thread.is_alive() or monotonic() >= deadline:
                    pytest.fail("WebSocket test server failed to start")
                sleep(0.02)
            yield client, engine, f"ws://127.0.0.1:{port}"
        finally:
            server.should_exit = True
            thread.join(timeout=5)
            app.dependency_overrides.pop(session_factory)


def test_status_sync_and_isolation(live_api):
    client, engine, host = live_api
    alice, bob, clara = [account(client, name) for name in ("Alice", "Bob", "Clara")]
    forest = client.post(TEAMS, headers=alice, json={"team_name": "forest"}).json()
    city = client.post(TEAMS, headers=clara, json={"team_name": "city"}).json()
    assert client.post(TEAMS + "/join", headers=bob, json={"invite_code": forest["invite_code"]}).status_code == 200
    forest_url = f"{TEAMS}/{forest['team_id']}"
    city_url = f"{TEAMS}/{city['team_id']}"
    endpoint = forest_url + "/members/me/status"

    def change(code):
        response = client.put(endpoint, headers=alice, json={"status_code": code})
        assert response.status_code == 200
        return response.json()

    def stream(url, headers):
        return connect(host + url + "/statuses/ws", additional_headers=headers, proxy=None, open_timeout=3)

    assert client.put(endpoint, headers=clara, json={"status_code": "read"}).status_code == 404
    assert client.get(forest_url + "/statuses", headers=clara).status_code == 404
    assert client.put(endpoint, headers=alice, json={"status_code": "unknown"}).status_code == 422
    for headers in [{}, clara]:
        with pytest.raises(InvalidStatus) as refused:
            with stream(forest_url, headers):
                pytest.fail("Unauthorized socket was accepted")
        assert refused.value.response.status_code == 403

    with stream(forest_url, bob) as b, stream(city_url, clara) as c:
        initial = json.loads(b.recv(timeout=3))
        assert initial == client.get(forest_url + "/statuses", headers=bob).json()
        assert [row["status_code"] for row in initial["members"]] == [None, None]
        assert json.loads(c.recv(timeout=3))["team_id"] == city["team_id"]
        changed = change("work")
        message = json.loads(b.recv(timeout=4))
        assert message["members"] == [changed, initial["members"][1]]
        change("work")
        with pytest.raises(TimeoutError):
            c.recv(timeout=1.25)
        with pytest.raises(TimeoutError):
            b.recv(timeout=0.2)

    change("read")
    final = change("rest")
    with stream(forest_url, bob) as b:
        assert json.loads(b.recv(timeout=3))["members"][0] == final
        with Session(engine) as db:
            db.execute(update(User).where(User.username == "Bob").values(is_active=False))
            db.commit()
        with pytest.raises(ConnectionClosed) as ended:
            b.recv(timeout=4)
        assert ended.value.rcvd.code == 1008
