"""Local media smoke test using two isolated Edge sessions and synthetic devices."""
from pathlib import Path
from secrets import token_urlsafe
from uuid import uuid4

import httpx
from playwright.sync_api import sync_playwright, expect

BASE = "http://127.0.0.1:18146"
session = uuid4().hex[:7]
accounts = [(role[0] + session, token_urlsafe(16)) for role in ("lead", "guest")]
with httpx.Client(base_url=BASE + "/api/v1") as api:
    for i, (name, password) in enumerate(accounts):
        body = dict(username=name, password=password)
        api.post("/auth/register", json=body).raise_for_status()
        token = api.post("/auth/login", json=body).raise_for_status().json()["access_token"]
        headers = {"Authorization": "Bearer " + token}
        if i == 0:
            team = api.post("/teams", json={"team_name": "실험 마을 " + session}, headers=headers).raise_for_status().json()
        else:
            api.post("/teams/join", json={"invite_code": team["invite_code"]}, headers=headers).raise_for_status()

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="msedge", headless=True, args=[
        "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
        "--auto-accept-this-tab-capture", "--autoplay-policy=no-user-gesture-required"])
    participants = []
    for name, password in accounts:
        page = browser.new_page()
        # Exercise the draft UI with the simulated provider used below.
        page.route("**/meeting-features", lambda route: route.fulfill(json={"ai_drafts": True}))
        page.goto(BASE + "/lab/")
        page.locator("#username").fill(name)
        page.locator("#password").fill(password)
        page.locator("#login button").click()
        expect(page.locator("#workspace")).to_be_visible()
        page.locator("#join").click()
        expect(page.locator("#presence")).to_contain_text(name, timeout=20000)
        participants.append(page)
    sender, receiver = participants
    expect(receiver.locator("#presence")).to_contain_text(accounts[0][0])
    for device, kind in (("audio","microphone"), ("video","camera"), ("screen","screen_share")):
        sender.locator("#" + device).click()
        tile = receiver.locator(f"figure[data-source='{kind}']")
        expect(tile).to_have_count(1, timeout=15000)
        media = tile.locator("video" if device != "audio" else "audio")
        # Wait for actual decoding/playback beyond signaling or DOM attachment.
        media.evaluate("(m) => new Promise((res,rej)=>{const end=Date.now()+12000; const t=setInterval(()=>{if(m.currentTime>0.2 && (!('videoWidth' in m)||m.videoWidth>0)){clearInterval(t);res()}else if(Date.now()>end){clearInterval(t);rej(Error('no decoded media'))}},100)})")
        print(kind, "received")
    preview = receiver.locator(".share-preview")
    expect(preview.locator("video")).to_be_visible()
    expect(receiver.locator("#viewer")).to_be_hidden()
    preview.click()
    receiver.wait_for_function("document.fullscreenElement?.id === 'viewer'")
    receiver.locator("#shrink").click()
    expect(receiver.locator("#viewer")).to_be_hidden()
    expect(preview.locator("video")).to_be_visible()
    sender.locator("#screen").click()
    expect(receiver.locator("figure[data-source='screen_share']")).to_have_count(0)
    sender.locator("#leave").click()
    expect(receiver.locator("#presence")).not_to_contain_text(accounts[0][0])
    expect(receiver.locator("#tracks figure")).to_have_count(0)
    # The model response is simulated here. The edited notice is posted to real local PostgreSQL.
    sender.route("**/ai/meeting-draft", lambda route: route.fulfill(json={
        "summary":"금요일 회의", "decisions":["리허설 진행"], "action_items":["발표 연습"], "notice_draft":"금요일 리허설"}))
    sender.locator("#notes").fill("금요일 발표 리허설을 한다.")
    sender.locator("#draft").click()
    expect(sender.locator("#notice")).to_have_value("금요일 리허설")
    sender.locator("#notice").fill("금요일 3시 리허설")
    with sender.expect_response(lambda r: r.url.endswith("/notices") and r.request.method=="POST") as posted:
        sender.locator("#publish").click()
    assert posted.value.ok
    expect(sender.locator("#status")).to_contain_text("공지 게시")
    # Easter eggs use completed memo lines and can be toggled off with the next matching line.
    notes = sender.locator("#notes")
    for phrase, selector in [
        ("grlab", "body.egg-wireframe"),
        ("chung-ang", "body.egg-puang"),
        ("rajaeheum", ".egg-github"),
        ("repiano", ".egg-piano"),
        ("회의 말고 회식", ".picnic"),
    ]:
        notes.fill(phrase)
        expect(sender.locator(selector)).to_have_count(1)
        notes.fill(phrase + "\n" + phrase)
        expect(sender.locator(selector)).to_have_count(0)
        notes.fill("")
    notes.fill("art&tec")
    notes.evaluate("(e) => { e.value='art&tech'; e.dispatchEvent(new InputEvent('input', {bubbles:true,isComposing:true})); }")
    expect(sender.locator(".egg-ending")).to_have_count(0)
    notes.dispatch_event("compositionend", {"data":"h"})
    expect(sender.locator(".egg-ending")).to_have_count(1)
    notes.dispatch_event("input")
    expect(sender.locator(".egg-ending")).to_have_count(1)
    expect(sender.locator(".egg-credit-names")).to_have_text(["라재흠", "송윤호, 이준원", "권지연 이채영"])
    notes.fill("art&tech\nart&tech")
    expect(sender.locator(".egg-ending")).to_have_count(0)
    print("PASS six memo Easter eggs, toggles, IME and ending credits")
    browser.close()
Path(".lab/demo.txt").write_text("\n".join(f"{u}  {p}" for u,p in accounts), encoding="utf-8")
print("PASS 2 participants, concurrent microphone/camera/display, stop and leave.")
