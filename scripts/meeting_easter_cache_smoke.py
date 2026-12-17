"""Exercise a panel upgrade with cached pre-easter-egg scripts, without a DB.

Run with `uv run --with playwright python scripts/meeting_easter_cache_smoke.py`.
Requires Edge and the SDK prepared by prepare-meeting-lab.ps1 in .lab/.
"""
import json
import re
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "meeting_lab"
html = (WEB / "index.html").read_text(encoding="utf-8")
legacy_html = re.sub(r"\?v=[^\"']+", "", html)
legacy_html = legacy_html.replace('<script src="easter-eggs.js"></script>', "")
legacy_plaza = (WEB / "plaza.js").read_text(encoding="utf-8").replace(
    "easterEggs.reset(Boolean(memoKey));", ""
)
phase = "legacy"
writes = []


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB), **kwargs)

    def log_message(self, *args):
        pass

    def respond(self, data, kind="application/json", cache="no-cache", headers=None):
        body = data.encode() if isinstance(data, str) else json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", cache)
        self.send_header("Content-Length", str(len(body)))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path == "/api/v1/auth/login":
            self.respond({"access_token": "fixture"})
        else:
            writes.append(self.path)
            self.send_error(400)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            shell = legacy_html if phase in {"legacy", "cached-legacy"} else html
            if phase == "mixed":
                shell = re.sub(r"\?v=[^\"']+", "", html)
            self.respond(shell, "text/html; charset=utf-8",
                         "max-age=86400" if phase == "cached-legacy" else "no-cache")
        elif path == "/plaza.js" and "?" not in self.path:
            self.respond(legacy_plaza, "application/javascript", "max-age=86400")
        elif path == "/sdk.js":
            self.respond((ROOT / ".lab/livekit-client.js").read_text(encoding="utf-8"), "application/javascript")
        elif path == "/api/v1/teams":
            headers = {}
            if phase == "repair" and "qa_assets=current" not in self.headers.get("Cookie", ""):
                headers = {"Clear-Site-Data": '"cache"', "Set-Cookie": "qa_assets=current; Path=/; HttpOnly; SameSite=Lax"}
            self.respond([{"team_id": i, "my_member_id": i, "team_name": "캐시 검사 " + str(i), "is_owner": False} for i in (1, 2)], headers=headers)
        elif path.endswith("/state"):
            self.respond({"team": {"size": 5}, "members": [{"id": 1, "slot": 0, "name": "테스트"}]})
        elif path.endswith("/meeting-features"):
            self.respond({"providers": {"openai": False, "gemini": False}})
        elif path.endswith("/attendance"):
            self.respond([{"identity": "1", "isMicrophoneEnabled": False}])
        else:
            super().do_GET()


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))

        def open_panel():
            page.goto(f"http://127.0.0.1:{server.server_address[1]}/")
            page.locator("#username").fill("fixture")
            page.locator("#password").fill("fixture")
            page.locator("#login button").click()
            expect(page.locator(".seat .elf")).to_have_count(1)

        open_panel()  # Warm WebView-like cache with the old plaza.js.
        phase = "mixed"
        open_panel()
        notes = page.locator("#notes")
        notes.fill("grlab")
        assert not page.locator("body").evaluate("e=>e.classList.contains('egg-wireframe')")
        print("REPRODUCED: cached old plaza.js leaves all easter eggs disabled")

        phase = "fixed"
        open_panel()  # Same browser cache, normal navigation, no cache clearing.
        for command, selector in [
            ("grlab", "body.egg-wireframe"),
            ("art&tech", ".egg-ending"),
            ("chung-ang", "body.egg-puang"),
            ("rajaeheum", ".egg-github"),
            ("repiano", ".egg-piano"),
            ("회의 말고 회식", ".picnic"),
        ]:
            notes.fill("")
            notes.press_sequentially(command)
            expect(page.locator(selector)).to_have_count(0)
            notes.dispatch_event("compositionend")
            expect(page.locator(selector)).to_have_count(0)
            page.locator("#save-memo").click()
            expect(page.locator(selector)).to_have_count(1)
            expect(page.locator("#status")).to_contain_text("켜짐")
            page.locator("#save-memo").click()  # Identical text, explicit second save.
            expect(page.locator(selector)).to_have_count(0)
            expect(page.locator("#status")).to_contain_text("꺼짐")
        notes.fill("grlab\nGRLAB")  # Duplicates toggle once in a save.
        page.locator("#save-memo").click()
        expect(page.locator("body.egg-wireframe")).to_have_count(1)
        notes.fill("ordinary memo")
        page.locator("#save-memo").click()
        expect(page.locator("body.egg-wireframe")).to_have_count(1)
        notes.fill("grlab")
        # Failed memo persistence must not toggle the effect or claim success.
        page.evaluate("() => {window.qaSetItem = Storage.prototype.setItem; Storage.prototype.setItem = function(){throw Error('quota')};}")
        page.locator("#save-memo").click()
        expect(page.locator("body.egg-wireframe")).to_have_count(1)
        expect(page.locator("#status")).to_contain_text("저장할 수 없어요")
        page.evaluate("() => {Storage.prototype.setItem = window.qaSetItem;}")
        page.locator("#save-memo").click()
        expect(page.locator("body.egg-wireframe")).to_have_count(0)
        notes.fill("repiano\nchung-ang\nrajaeheum")
        page.locator("#save-memo").click()
        expect(page.locator(".egg-piano")).to_have_count(1)
        expect(page.locator(".egg-github")).to_have_count(1)
        expect(page.locator("body.egg-puang")).to_have_count(1)
        page.wait_for_function("document.querySelector('.egg-piano-motion').naturalWidth > 0")
        page.locator("#teams").select_option("2")
        expect(page.locator(".egg-piano,.egg-github,body.egg-puang")).to_have_count(0)
        page.locator("#teams").select_option("1")
        expect(notes).to_have_value("repiano\nchung-ang\nrajaeheum")
        expect(page.locator(".egg-piano,.egg-github,body.egg-puang")).to_have_count(0)
        page.locator("#save-memo").click()
        expect(page.locator(".egg-piano")).to_have_count(1)
        # The real app also kept the HTML itself fresh in its cache. Updating
        # asset URLs and response cache headers alone cannot reach that client.
        context = browser.new_context()
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        phase = "cached-legacy"
        open_panel()
        page.evaluate("localStorage.setItem('meeting-notes/1/1', 'keep my memo')")
        phase = "fixed"
        open_panel()
        assert page.evaluate("typeof easterEggs") == "undefined"
        print("REPRODUCED: fresh cached HTML still omits easter-eggs.js after the asset-URL fix")
        phase = "repair"
        open_panel()  # Legacy team-list fetch receives the cache-only eviction.
        assert page.evaluate("typeof easterEggs") == "undefined"
        expect(page.locator("#notes")).to_have_value("keep my memo")
        phase = "fixed"
        open_panel()  # Next panel opening downloads the current HTML.
        page.locator("#notes").fill("grlab")
        expect(page.locator("body.egg-wireframe")).to_have_count(0)
        page.locator("#save-memo").click()
        expect(page.locator("body.egg-wireframe")).to_have_count(1)
        assert page.evaluate("localStorage.getItem('meeting-notes/1/1')") == "grlab"
        assert any(cookie["name"] == "qa_assets" for cookie in context.cookies())
        print("PASS: legacy HTML evicted on team fetch; next opening works; memo storage and cookies preserved")
        assert not writes, writes
        assert not errors, errors
        browser.close()
        print("PASS: six commands toggle only on successful save, repeat save, duplicates, combined effects, team reset, restored memo, storage failure; no API writes")
finally:
    server.shutdown()
