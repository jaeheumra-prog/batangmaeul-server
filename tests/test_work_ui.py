"""Two independent browser contexts against the FastAPI test DB and local web assets."""
import os
from pathlib import Path
import pytest

pytestmark = pytest.mark.skipif(os.environ.get("ELF_WORK_UI") != "1", reason="requires local Edge and prepared web SDK")


def test_two_member_workflow(village, tmp_path, monkeypatch):
    from app.services import parcel
    monkeypatch.setattr(parcel, "ROOT", tmp_path / "parcels")
    from playwright.sync_api import sync_playwright, expect
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    client, _, alice, bob, _, forest, _, ids = village
    root = Path(__file__).resolve().parents[1]
    web = FastAPI()
    @web.get("/meeting/sdk.js")
    def sdk():
        return FileResponse(root/".lab/livekit-client.js", media_type="application/javascript")
    web.mount("/meeting", StaticFiles(directory=root/"meeting_lab",html=True))
    static = TestClient(web)
    errors=[]
    def serve(route):
        req=route.request
        path=req.url.split("http://localhost",1)[1]
        if path.endswith("/meeting-features"):
            route.fulfill(json={"providers":{}})
        elif path.endswith("/rtc/attendance"):
            route.fulfill(json=[])
        else:
            dest=client if path.startswith("/api/") else static
            res=dest.request(req.method,path,headers=req.headers,content=req.post_data_buffer)
            route.fulfill(status=res.status_code,content_type=res.headers.get("content-type","text/plain"),body=res.content)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="msedge",headless=True)
        def login(user):
            p=browser.new_page(viewport={"width":860,"height":690})
            p.on("pageerror",lambda err:errors.append(str(err)))
            p.route("http://localhost/**",serve)
            p.goto("http://localhost/meeting/?view=work&team="+str(forest["team_id"]))
            p.locator("#username").fill(user)
            p.locator("#password").fill("local test passphrase only")
            p.locator("#login button").click()
            expect(p.get_by_text("아직 등록된 작업이 없어요.")).to_be_visible()
            return p
        a,b=login("Alice"),login("Bob")
        a.locator("#work-add").click()
        a.locator("[name=title]").fill("에셋 검토")
        a.locator("[name=criteria]").fill("집 위 이름표 확인")
        a.locator("#work-form button.primary").click()
        a.locator("#work-content summary").click()
        a.get_by_role("button",name="오늘 작업 시작").click()
        expect(a.locator("#work-current")).to_contain_text("Alice")
        a.get_by_role("button",name="도움 요청").click()
        a.locator("#work-dialog textarea").fill("이름표 간격")
        a.locator("#work-dialog button.primary").click()
        expect(a.locator(".work-meta").first).to_contain_text("이름표 간격")
        a.get_by_role("button",name="검토 요청").click()
        a.locator("[name=reviewer]").select_option(str(ids["Bob"]))
        a.locator("[name=file]").set_input_files({"name":"review.txt","mimeType":"text/plain","buffer":b"Review result"})
        a.locator("[name=link]").fill("https://example.org/build")
        a.locator("#work-dialog button.primary").click()
        expect(a.locator("#work-content h2")).to_have_text("검토 중 · 1")
        snap=client.get(f"/api/v1/teams/{forest['team_id']}/state",headers=bob).json()
        assert any(p["file_name"]=="review.txt" for p in snap["parcels"])
        b.locator("#work-content summary").wait_for(timeout=18000)
        b.locator("#work-content summary").click()
        b.get_by_role("button",name="완료",exact=True).click()
        b.locator("#work-dialog textarea").fill("간격 확인 완료")
        b.locator("#work-dialog button.primary").click()
        expect(b.locator("#work-content h2")).to_have_text("완료 · 1")
        a.locator("#work-map-tab").click()
        assert not errors,errors
        expect(a.locator(".work-heat button")).to_have_count(91)
        expect(a.locator(".work-heat .attend")).to_have_count(1)
        assert not errors, errors
        browser.close()
