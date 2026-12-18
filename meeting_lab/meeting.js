const $ = id => document.getElementById(id);
const {Room, RoomEvent: E, Track} = LivekitClient;
let token, teams, room, requestId, revision = 0;
const endpoint = suffix => '/api/v1/teams/' + $('teams').value + suffix;
async function api(path, method = 'GET', body) {
    const headers = {'Content-Type': 'application/json'};
    if (token) headers.Authorization = 'Bearer ' + token;
    const res = await fetch(path, {method, headers, body: JSON.stringify(body), cache: 'no-store'});
    villageSky.sync(res.headers.get('X-Server-Time'));
    const data = await res.json();
    if (!res.ok) throw Error(typeof data.detail === 'string' ? data.detail : '입력값을 확인하세요.');
    return data;
}
function action(id, run, event = 'click') {
    $(id).addEventListener(event, async e => {
        e.preventDefault();
        const button = event === 'submit' ? e.target.querySelector('button') : e.currentTarget;
        button.disabled = true;
        $('status').textContent = '';
        try { await run(); } catch (err) { $('status').textContent = err.message; }
        finally { button.disabled = false; controls(); }
    });
}
function controls() {
    const connected = room?.state === 'connected';
    $('join').disabled = !!room;
    $('leave').disabled = !room;
    $('teams').disabled = !!room;
    for (const id of ['audio','video','screen']) $(id).disabled = !connected;
    const p = room?.localParticipant;
    $('audio').textContent = p?.isMicrophoneEnabled ? '마이크 켜짐' : '마이크 꺼짐';
    $('video').textContent = p?.isCameraEnabled ? '카메라 켜짐' : '카메라 꺼짐';
    $('screen').textContent = p?.isScreenShareEnabled ? '공유 중지' : '내 화면 공유';
    $('room-state').textContent = connected ? '회의 중' : room ? '연결 중…' : '입장 전';
    for (const [id, on] of [['audio', p?.isMicrophoneEnabled], ['video', p?.isCameraEnabled], ['screen', p?.isScreenShareEnabled]]) {
        $(id).setAttribute('aria-pressed', String(Boolean(on)));
    }
    plaza.render(room);
    $('presence').textContent = connected ? '참가 중 · ' + [p, ...room.remoteParticipants.values()].map(v => v.name).join(', ') : '회의에 참가하면 마이크와 카메라를 켤 수 있어요.';
}
function attach(track, pub, participant) {
    if (participant.isLocal && track.kind === 'audio') return;
    const tile = document.createElement('figure');
    tile.id = 'track-' + pub.trackSid;
    tile.dataset.source = pub.source;
    tile.hidden = pub.source === 'camera' && pub.isMuted;
    if ($(tile.id)) return;
    const media = track.attach();
    media.autoplay = true;
    media.playsInline = true;
    media.muted = participant.isLocal;
    const caption = document.createElement('figcaption');
    const labels = {camera:'카메라', microphone:'마이크', screen_share:'공유 화면', screen_share_audio:'공유 소리'};
    caption.textContent = participant.name + ' · ' + (labels[pub.source] || '통화');
    tile.append(media, caption);
    if (pub.source === 'screen_share') plaza.addShare(pub.trackSid, participant, tile, media);
    else $('tracks').append(tile);
}
function remove(track, pub) {
    plaza.removeShare(pub.trackSid);
    track?.detach().forEach(el => el.remove());
    $('track-' + pub.trackSid)?.remove();
}
function mediaChanged(pub) {
    const tile = $('track-' + pub.trackSid);
    if (tile && pub.source === 'camera') tile.hidden = pub.isMuted;
    controls();
}
async function changeTeam() {
    const expected = ++revision;
    $('draft').disabled = $('provider').disabled = true;
    $('review').hidden = true;
    $('notes').value = $('notice').value = $('result').textContent = '';
    $('settings').hidden = true;
    const team = teams.find(t => t.team_id === Number($('teams').value));
    workBoard.teamChanged();
    if (workBoard.workOnly) return;
    plaza.reset(team);
    $('ai-hint').textContent = '';
    const state = await api(endpoint('/state'));
    if (expected !== revision) return;
    villageSky.sync(state.server_time);
    plaza.setRoster(state);
    void plaza.refreshLobby();
    const features = await api(endpoint('/meeting-features'));
    if (expected !== revision) return;
    const providers = features.providers || {openai: features.ai_drafts};
    for (const option of $('provider').options) {
        const name = option.value === 'gemini' ? 'Gemini Flash-Lite' : 'OpenAI';
        option.disabled = !providers[option.value];
        option.textContent = option.disabled ? name + ' · 키 필요' : name;
    }
    const available = Array.from($('provider').options).find(option => !option.disabled);
    if (available && !$('provider').selectedOptions[0]?.matches(':enabled')) $('provider').value = available.value;
    $('draft').disabled = $('provider').disabled = !available;
    $('draft').textContent = 'AI로 정리';
    $('ai-hint').textContent = available ? '' : '서버 키를 넣으면 AI 정리를 쓸 수 있어요.';
    if (team?.is_owner) {
        $('link').value = state.team.meeting_url || '';
        $('settings').hidden = false;
    }
}
async function showWorkspace() {
    if (workBoard.workOnly) {
        await api('/api/v1/users/me');
        $('login').hidden = true;
        workBoard.teamChanged();
        return;
    }
    teams = await api('/api/v1/teams');
    if (!teams.length) throw Error('옆집엘프에서 마을을 만들거나 참가하세요.');
    $('teams').replaceChildren(...teams.map(t => new Option(t.team_name, t.team_id)));
    const preferred = new URLSearchParams(location.search).get('team');
    if (teams.some(t => String(t.team_id) === preferred)) $('teams').value = preferred;
    $('village-picker').hidden = false;
    $('workspace').hidden = false;
    $('login').hidden = true;
    await changeTeam();
}
const embedded = new URLSearchParams(location.search).get("panel") === "1" && window.chrome?.webview;
if (embedded) {
    $('close-panel').hidden = false;
    $('close-panel').onclick = () => window.chrome.webview.postMessage('close-panel');
    window.chrome.webview.addEventListener('message', ({data}) => {
        if (data?.type !== 'window-frame') return;
        document.body.classList.add('app-window');
        document.body.classList.toggle('maximized', data.maximized);
        $('minimize-panel').hidden = $('maximize-panel').hidden = false;
        const label = data.maximized ? '창 크기 복원' : '창 최대화';
        $('maximize-panel').setAttribute('aria-label', label);
        $('maximize-panel').title = label;
        $('maximize-panel').textContent = data.maximized ? '❐' : '□';
    });
    const frameAction = name => window.chrome.webview.postMessage(name);
    $('minimize-panel').onclick = () => frameAction('minimize-window');
    $('maximize-panel').onclick = () => frameAction('maximize-window');
    // The host owns the drag and resize loop, including DPI and monitor changes.
    const header = document.querySelector('header');
    header.addEventListener('pointerdown', e => {
        if (!document.body.classList.contains('app-window') || e.button !== 0 ||
            e.target.closest('button,label,input,select')) return;
        e.preventDefault();
        frameAction('drag-window');
    });
    for (const edge of ['n','e','s','w','ne','nw','se','sw']) {
        const grip = document.createElement('div');
        grip.className = 'resize-grip ' + edge;
        grip.setAttribute('aria-hidden','true');
        grip.onpointerdown = e => {
            if (e.button !== 0) return;
            e.preventDefault();
            frameAction('resize-' + edge);
        };
        document.body.append(grip);
    }
    window.chrome.webview.postMessage('panel-ready');
    frameAction('use-window-frame');
    window.chrome.webview.addEventListener("message", async ({data}) => {
        if (typeof data !== "string" || token) return;
        token = data;
        try { await showWorkspace(); }
        catch { token = null; $('status').textContent = '세션을 확인할 수 없어요. 다시 로그인하세요.'; }
    });
}
action('login', async () => {
    const auth = await api('/api/v1/auth/login','POST',{username:$('username').value,password:$('password').value});
    token = auth.access_token;
    $('password').value = '';
    await showWorkspace();
},'submit');
action('teams', changeTeam, 'change');
action('save', async () => {
    await api(endpoint('/meeting-link'),'PUT',{meeting_url:$('link').value.trim()});
    $('status').textContent = '회의 주소를 저장했어요.';
});
action('join', async () => {
    const current = room = new Room();
    controls();
    current.on(E.TrackSubscribed, attach).on(E.TrackUnsubscribed, remove)
        .on(E.LocalTrackPublished, (pub,p) => { if (pub.track) attach(pub.track,pub,p); controls(); })
        .on(E.LocalTrackUnpublished, pub => { remove(pub.track,pub); controls(); })
        .on(E.ActiveSpeakersChanged, () => plaza.render(room)).on(E.TrackMuted,mediaChanged).on(E.TrackUnmuted,mediaChanged)
        .on(E.TrackPublished, controls).on(E.TrackUnpublished, controls)
        .on(E.ParticipantConnected,controls).on(E.ParticipantDisconnected,controls)
        .on(E.ConnectionStateChanged,controls).on(E.Disconnected, () => {
            if (room === current) { room = null; plaza.clearShares(); $('tracks').replaceChildren(); controls(); }
        });
    try {
        const ticket = await api(endpoint('/rtc/token'),'POST');
        if (room !== current) return;
        await current.connect(ticket.url, ticket.token);
        await current.startAudio();
    } catch (err) {
        await current.disconnect();
        if (room === current) room = null;
        throw err;
    }
});
action('leave', async () => { const old = room; room = null; await old?.disconnect(); plaza.clearShares(); $('tracks').replaceChildren(); });
action('audio', () => room.localParticipant.setMicrophoneEnabled(!room.localParticipant.isMicrophoneEnabled));
action('video', () => room.localParticipant.setCameraEnabled(!room.localParticipant.isCameraEnabled));
action('screen', () => room.localParticipant.setScreenShareEnabled(!room.localParticipant.isScreenShareEnabled, {audio:false}));
action('draft', async () => {
    const expected = revision;
    $('review').hidden = true;
    const data = await api(endpoint('/ai/meeting-draft'),'POST',{notes:$('notes').value,provider:$('provider').value});
    if (revision !== expected) return;
    $('result').textContent = [data.summary, '결정 사항', ...data.decisions, '할 일', ...data.action_items].join('\n');
    $('notice').value = data.notice_draft;
    requestId = crypto.randomUUID();
    $('review').hidden = false;
});
action('publish', async () => {
    await api(endpoint('/notices'),'POST',{client_request_id:requestId,body_text:$('notice').value});
    $('review').hidden = true; $('status').textContent = '공지 게시를 완료했어요.';
});
window.addEventListener('pagehide', () => room?.disconnect());
