// The lobby uses a read-only attendance snapshot. Inside the room LiveKit supplies live events.
const plaza = (() => {
    const el = id => document.getElementById(id);
    const seats = el('seats'), viewer = el('viewer'), video = viewer.querySelector('video');
    let members = [], capacity = 0, memoKey, lobby = null, generation = 0;
    let signature, joinedAt, activeShare, idleTimer, opener;
    const shares = new Map();
    function image(name) {
        const img = document.createElement('img');
        img.alt = ''; img.src = 'art/' + name + '.png';
        return img;
    }
    function tick() {
        if (!joinedAt) return;
        const elapsed = Math.floor((Date.now() - joinedAt) / 1000);
        el('room-state').textContent = '회의 중 · ' + Math.floor(elapsed / 60) + ':' + String(elapsed % 60).padStart(2,'0');
    }
    setInterval(tick, 1000);
    function render(current) {
        const connected = current?.state === 'connected';
        const people = connected ? [current.localParticipant, ...current.remoteParticipants.values()] : lobby || [];
        const byId = new Map(people.map(p => [String(p.identity), p]));
        const speakers = new Set(connected ? current.activeSpeakers.map(p => p.identity) : []);
        el('count').textContent = (connected || lobby ? byId.size : '–') + '/' + (capacity || '–');
        el('join').hidden = connected;
        el('leave').hidden = !current;
        joinedAt = connected ? joinedAt || Date.now() : null;
        el('room-state').classList.toggle('live', Boolean(connected));
        tick();
        const mic = !!current?.localParticipant.isMicrophoneEnabled;
        el('view-audio').setAttribute('aria-pressed',String(mic));
        el('view-audio').textContent = mic ? '마이크 켜짐' : '마이크 꺼짐';
        const speaker = people.find(p => speakers.has(p.identity));
        el('speaker').textContent = speaker ? speaker.name + ' 말하는 중' : '';
        const slots = Array.from({length:capacity},(_,i) => members.find(m => m.slot === i));
        const next = String(!!current) + JSON.stringify(slots.map(m => {
            if (!m) return null;
            const p = byId.get(String(m.id));
            return [m, !!p, !!p?.isMicrophoneEnabled, !!p?.isScreenShareEnabled, speakers.has(String(m.id)), !!(connected || lobby)];
        }));
        if (signature === next) return;
        el('shares').querySelectorAll('[data-lobby]').forEach(button => button.remove());
        if (!current) {
            for (const person of people.filter(p => p.isScreenShareEnabled)) {
                const member = members.find(m => String(m.id) === person.identity);
                if (!member) continue;
                const button = document.createElement('button');
                button.className = 'share'; button.dataset.lobby = '';
                button.textContent = '참가해서 ' + member.name + '의 화면 보기';
                button.onclick = () => el('join').click();
                el('shares').append(button);
            }
        }
        signature = next;
        const row = document.createDocumentFragment();
        for (const [i,m] of slots.entries()) {
            if (i === Math.ceil(capacity / 2)) {
                const fire = image('village_fire_02'); fire.className = 'fire'; row.append(fire);
            }
            const seat = document.createElement('div'); seat.className = 'seat';
            row.append(seat);
            if (!m) continue;
            const p = byId.get(String(m.id));
            const tag = document.createElement('span'); tag.className = 'name';
            if (p) {
                const elf = document.createElement('span'); elf.className = 'elf';
                const kinds = ['santa','stripe','hood'];
                const kind = kinds.indexOf(m.elf_kind || kinds[i % 3]);
                const color = m.elf_color ?? [0,6,4,3,1,7][i];
                elf.style.backgroundPosition = (color * 100 / 7) + '% ' + (Math.max(0,kind) * 50) + '%';
                seat.append(elf);
                if (speakers.has(String(m.id))) {
                    seat.classList.add('talking');
                    const wave = document.createElement('i'); wave.className = 'wave'; tag.append(wave);
                } else if (!p.isMicrophoneEnabled) tag.append(image('ui_icon_mic_off'));
                if (p.isScreenShareEnabled) tag.append(image('ui_icon_screen'));
            } else seat.classList.add('absent');
            tag.append(m.name + (!p && (connected || lobby) ? ' · 아직' : ''));
            tag.title = tag.textContent; seat.append(tag);
        }
        seats.replaceChildren(row);
    }
    function reset(team) {
        stopPicnic();
        generation++; lastPoll = 0; members = []; capacity = 0; lobby = null; signature = null;
        memoKey = team ? 'meeting-notes/' + team.team_id + '/' + team.my_member_id : null;
        try { el('notes').value = memoKey ? localStorage.getItem(memoKey) || '' : ''; } catch {}
        easterEggs.reset(Boolean(memoKey));
        updateSave(); render(null);
    }
    function setRoster(state) {
        members = state.members; capacity = state.team.size; render(room);
    }
    let lastPoll = 0;
    async function refreshLobby() {
        if (!capacity || room || document.hidden || Date.now() - lastPoll < 4000) return;
        lastPoll = Date.now();
        const expected = generation;
        let participants;
        try { participants = await api(endpoint('/rtc/attendance')); } catch { participants = null; }
        if (expected === generation && !room) { lobby = participants; render(null); }
    }
    setInterval(refreshLobby, 5000);
    let picnic;
    function stopPicnic() {
        picnic?.remove();
        picnic = null;
    }
    function showPicnic() {
        if (picnic) return;
        picnic = document.createElement('div');
        picnic.className = 'picnic';
        const message = document.createElement('div');
        message.className = 'picnic-message';
        message.setAttribute('role', 'status');
        message.textContent = '이 안건은 맛있네요';
        const scene = document.createElement('div');
        scene.className = 'picnic-scene';
        scene.setAttribute('aria-hidden', 'true');
        const guests = members.length ? members.slice(0, 6) : [{}, {}, {}];
        guests.forEach((member, i) => {
            if (i === Math.floor(guests.length / 2)) {
                const fire = image('village_fire_02');
                fire.className = 'picnic-fire';
                scene.append(fire);
            }
            const guest = document.createElement('span');
            guest.className = i >= Math.floor(guests.length / 2) ? 'picnic-guest right' : 'picnic-guest';
            const elf = document.createElement('span');
            elf.className = 'picnic-elf';
            const kind = Math.max(0, ['santa', 'stripe', 'hood'].indexOf(member.elf_kind || 'santa'));
            const color = member.elf_color ?? i % 8;
            elf.style.backgroundPosition = (color * 100 / 7) + '% ' + (kind * 50) + '%';
            const stick = document.createElement('span');
            stick.className = 'picnic-stick';
            stick.append(image('marshmallow-skewer'));
            guest.append(elf, stick);
            scene.append(guest);
        });
        picnic.append(message, scene);
        el('seats').closest('.stage').append(picnic);

    }
    function updateSave() { el('save-memo').disabled = !memoKey || !el('notes').value.trim(); }
    el('notes').addEventListener('input', updateSave);

    el('save-memo').onclick = () => {
        if (!memoKey) return;
        try { localStorage.setItem(memoKey, el('notes').value); }
        catch { el('status').textContent = '이 기기에 메모를 저장할 수 없어요.'; return; }
        const changes = easterEggs.applySaved();
        el('status').textContent = '이 기기에 회의 메모를 저장했어요.' + (changes.length ? ' ' + changes.join(' · ') : '');
    };
    function wake() {
        viewer.classList.remove('idle'); clearTimeout(idleTimer);
        idleTimer = setTimeout(() => viewer.classList.add('idle'),3000);
    }
    function closeView() {
        if (!activeShare) return;
        activeShare = null; clearTimeout(idleTimer);
        if (document.fullscreenElement === viewer) document.exitFullscreen().catch(() => {});
        video.srcObject = null; viewer.hidden = true;
        document.querySelector('main').inert = false;
        (opener?.isConnected ? opener : el('audio')).focus(); opener = null;
    }
    function addShare(id, participant, tile, media) {
        const button = document.createElement('button');
        button.className = 'share-preview';
        const label = participant.name + '의 공유 화면';
        button.setAttribute('aria-label', label + ' 전체 화면으로 보기');
        tile.querySelector('figcaption').textContent = label + ' · 전체 화면 ↗';
        button.append(media);
        tile.prepend(button);
        el('shares').append(tile);
        button.onclick = () => {
            opener = button; activeShare = id; viewer.hidden = false;
            document.querySelector('main').inert = true; video.srcObject = media.srcObject;
            el('view-name').textContent = participant.name + '의 화면'; viewer.focus(); wake();
            viewer.requestFullscreen?.().catch(() => {}); video.play().catch(() => {});
        };
        shares.set(id,tile);
    }
    function removeShare(id) {
        const tile = shares.get(id);
        if (!tile) return;
        tile.remove(); shares.delete(id);
        if (activeShare === id) { closeView(); el('status').textContent = '화면 공유가 끝났어요.'; }
    }
    el('shrink').onclick = el('exit-view').onclick = closeView;
    el('view-audio').onclick = () => el('audio').click();
    el('view-leave').onclick = () => { closeView(); el('leave').click(); };
    video.ondblclick = closeView;
    for (const event of ['pointermove','pointerdown','keydown','focusin']) viewer.addEventListener(event,wake);
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && activeShare) closeView(); });
    document.addEventListener('fullscreenchange', () => { if (!document.fullscreenElement) closeView(); });
    return {render,reset,setRoster,refreshLobby,addShare,removeShare,setPicnic(on) { if (on) showPicnic(); else stopPicnic(); },clearShares() { lobby = null; for (const id of shares.keys()) removeShare(id); }};
})();
