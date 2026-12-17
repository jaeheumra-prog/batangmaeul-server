from fastapi import FastAPI, Response
from fastapi.testclient import TestClient

from app.main import server_time


def test_legacy_panel_cache_eviction_is_once_per_version():
    harness = FastAPI()
    harness.middleware("http")(server_time)

    @harness.get("/api/v1/teams")
    def teams():
        return []

    client = TestClient(harness, base_url="https://testserver")
    client.cookies.set("existing_session", "preserve")
    first = client.get("/api/v1/teams", headers={"Sec-Fetch-Site": "same-origin"})
    assert first.headers["clear-site-data"] == '"cache"'
    assert first.headers["cache-control"] == "no-store"
    cookie = first.headers["set-cookie"]
    assert "Secure" in cookie and "HttpOnly" in cookie and "SameSite=lax" in cookie
    assert client.cookies["existing_session"] == "preserve"
    second = client.get("/api/v1/teams", headers={"Sec-Fetch-Site": "same-origin"})
    assert "clear-site-data" not in second.headers
    assert "set-cookie" not in second.headers
    assert "clear-site-data" not in client.get("/api/v1/teams").headers


def test_cache_eviction_ignores_non_browser_and_failed_requests():
    harness = FastAPI()
    harness.middleware("http")(server_time)

    @harness.get("/api/v1/teams")
    def teams(fail: bool = False):
        return Response(status_code=401 if fail else 200)

    client = TestClient(harness, base_url="https://testserver")
    assert "clear-site-data" not in client.get("/api/v1/teams").headers
    assert "clear-site-data" not in client.get("/api/v1/teams", headers={"Sec-Fetch-Site": "cross-site"}).headers
    assert "clear-site-data" not in client.get("/api/v1/teams?fail=true", headers={"Sec-Fetch-Site": "same-origin"}).headers
