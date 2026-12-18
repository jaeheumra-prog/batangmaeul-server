"""Personal workbench in two authenticated browser contexts on an isolated database."""
import os
from pathlib import Path
import pytest

pytestmark = pytest.mark.skipif(os.environ.get("ELF_WORK_UI") != "1", reason="local Edge and web SDK required")


def test_personal_calendar(village):
    from playwright.sync_api import sync_playwright, expect
    from fastapi import FastAPI
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles
    from fastapi.testclient import TestClient

    client, _, _, bob, _, _, _, _ = village
    root = Path(__file__).resolve().parents[1]
    web = FastAPI()
    @web.get("/meeting/sdk.js")
    def sdk():
        return FileResponse(root/".lab/livekit-client.js", media_type="application/javascript")
    web.mount("/meeting", StaticFiles(directory=root/"meeting_lab", html=True))
    static = TestClient(web)
    def serve(route):
        req = route.request
        path = req.url.split("http://localhost", 1)[1]
        dest = client if path.startswith("/api/") else static
        res = dest.request(req.method, path, headers=req.headers, content=req.post_data_buffer)
        route.fulfill(status=res.status_code, content_type=res.headers.get("content-type","text/plain"), body=res.content)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        def login(user, width):
            page = browser.new_page(viewport={"width":width,"height":690})
            page.route("http://localhost/**",serve)
            page.goto("http://localhost/meeting/?station=work")
            page.get_by_label("아이디").fill(user)
            page.get_by_label("비밀번호").fill("local test passphrase only")
            page.locator("#login button").click()
            expect(page.get_by_text("이날의 할 일이 없어요.")).to_be_visible()
            return page
        a = login("Alice",860)
        selected = a.locator("#calendar-days [aria-pressed=true]").get_attribute("data-day")
        a.get_by_label("새 할 일").fill("발표 표지")
        a.get_by_role("button",name="추가",exact=True).click()
        a.get_by_role("button",name="메모 추가").click()
        a.get_by_label("발표 표지 메모").fill("그림 확인")
        a.get_by_role("button",name="저장").click()
        expect(a.locator("#todo-list p")).to_have_text("그림 확인")
        box = a.get_by_role("checkbox",name="발표 표지")
        box.check()
        expect(a.locator("#todo-list s")).to_have_text("발표 표지")
        a.get_by_role("button",name="다음 달").click()
        expect(a.get_by_text("이날의 할 일이 없어요.")).to_be_visible()
        a.get_by_label("새 할 일").fill("다음 달 일정")
        a.get_by_role("button",name="추가",exact=True).click()
        expect(a.get_by_role("checkbox",name="다음 달 일정")).to_be_visible()
        a.get_by_role("button",name="오늘로").click()
        expect(box).to_be_checked()
        box.uncheck()
        expect(a.locator("#todo-list s")).to_have_count(0)
        expect(a.locator("#todo-list p")).to_have_text("그림 확인")
        b = login("Bob",390)
        expect(b.get_by_text("발표 표지")).to_have_count(0)
        assert b.evaluate("document.documentElement.scrollWidth <= innerWidth")
        base = "/api/v1/me/checklist"
        from sqlalchemy import select
        from app.models.checklist import PersonalTodo
        with village[1].connect() as conn:
            todo_id = conn.scalar(select(PersonalTodo.id).where(PersonalTodo.title=="발표 표지"))
        assert client.patch(f"{base}/{todo_id}",headers=bob,json={"done":True,"version":1}).status_code==404
        assert client.get(base, params={"month":selected}).status_code==401
        browser.close()
