const easterEggs = (() => {
    const notes = document.getElementById('notes');
    const stage = document.querySelector('.stage');
    const commands = ['grlab', 'art&tech', 'chung-ang', 'rajaeheum', 'repiano', '회의 말고 회식'];
    const active = new Set();
    let previous = new Map(), enabled = false, creditsTimer;
    const nodes = new Map();

    // This filter changes rendered pixels. Source images and media tracks keep their original data.
    const filter = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    filter.classList.add('egg-filter-defs');
    filter.setAttribute('aria-hidden', 'true');
    filter.innerHTML = '<defs><filter id="egg-wire" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">' +
        '<feColorMatrix type="saturate" values="0"/>' +
        '<feConvolveMatrix order="3" kernelMatrix="-1 -1 -1 -1 8 -1 -1 -1 -1" preserveAlpha="true"/>' +
        '<feColorMatrix type="matrix" values="0 0 0 0 .35  0 0 0 0 1  0 0 0 0 .75  3 3 3 0 0" result="edges"/>' +
        '<feFlood flood-color="#0b2028" result="paper"/>' +
        '<feMerge><feMergeNode in="paper"/><feMergeNode in="edges"/></feMerge></filter></defs>';
    document.body.append(filter);

    function counts() {
        const found = new Map();
        for (const line of notes.value.split(/\r?\n/)) {
            const command = line.trim().toLowerCase();
            if (commands.includes(command)) found.set(command, (found.get(command) || 0) + 1);
        }
        return found;
    }
    function add(command, element) {
        element.dataset.easterEgg = command;
        stage.append(element);
        nodes.set(command, element);
    }
    function setEffect(command, on) {
        nodes.get(command)?.remove();
        nodes.delete(command);
        switch (command) {
        case 'grlab':
            document.body.classList.toggle('egg-wireframe', on);
            if (on) {
                const grid = document.createElement('div');
                grid.className = 'egg-wire-grid';
                grid.setAttribute('aria-hidden', 'true');
                add(command, grid);
            }
            break;
        case 'art&tech':
            clearTimeout(creditsTimer);
            if (on) {
                const ending = document.createElement('div');
                ending.className = 'egg-ending';
                ending.setAttribute('role', 'region');
                ending.setAttribute('aria-label', '옆집엘프 제작 크레딧');
                const logo = document.createElement('img');
                logo.className = 'egg-ending-logo';
                logo.src = 'art/art-tech-logo.png';
                logo.alt = 'College of Art & Technology';
                const creditsWindow = document.createElement('div');
                creditsWindow.className = 'egg-credits-window';
                const roll = document.createElement('div');
                roll.className = 'egg-credits-roll';
                for (const [role, names] of [
                    ['서버 및 개발', '라재흠'],
                    ['기능 구현 및 개발', '송윤호, 이준원'],
                    ['에셋 및 UIUX', '권지연 이채영']
                ]) {
                    const group = document.createElement('div');
                    group.className = 'egg-credit-group';
                    const label = document.createElement('p');
                    label.className = 'egg-credit-role';
                    label.textContent = role;
                    const people = document.createElement('p');
                    people.className = 'egg-credit-names';
                    people.textContent = names;
                    group.append(label, people);
                    roll.append(group);
                }
                creditsWindow.append(roll);
                ending.append(logo, creditsWindow);
                add(command, ending);
                creditsTimer = setTimeout(() => {
                    if (nodes.get(command) !== ending) return;
                    ending.remove();
                    nodes.delete(command);
                    active.delete(command);
                }, 22000);
            }
            break;
        case 'chung-ang':
            document.body.classList.toggle('egg-puang', on);
            break;
        case 'rajaeheum':
            document.body.classList.toggle('egg-rajaeheum', on);
            if (on) {
                const credit = document.createElement('div');
                credit.className = 'egg-github';
                const link = document.createElement('a');
                link.href = 'https://github.com/jaeheumra-prog';
                link.target = '_blank';
                link.rel = 'noopener noreferrer';
                link.textContent = 'github.com/jaeheumra-prog';
                const copy = document.createElement('button');
                copy.type = 'button';
                copy.textContent = '주소 복사';
                copy.onclick = async () => {
                    try {
                        await navigator.clipboard.writeText(link.href);
                        copy.textContent = '복사됨';
                    } catch { copy.textContent = '링크를 선택해 복사하세요'; }
                };
                credit.append(link, copy);
                add(command, credit);
            }
            break;
        case 'repiano':
            if (on) {
                const piano = document.createElement('div');
                piano.className = 'egg-piano';
                piano.setAttribute('aria-label', '새끼손가락 A5에서 엄지 B4로 이동하는 피아노 손동작');
                const caption = document.createElement('div');
                caption.className = 'egg-piano-caption';
                caption.textContent = 'RePiano · A5 → B4';
                const picture = document.createElement('picture');
                const still = document.createElement('source');
                still.media = '(prefers-reduced-motion: reduce)';
                still.srcset = 'art/repiano-transition-still.png';
                const motion = document.createElement('img');
                // Groov2Vid slide_set_01/transparent/03_transition_A5_B4_extended_guided.gif
                motion.src = 'art/repiano-transition.gif';
                motion.alt = 'Groov2Vid 연구 렌더링, A5 새끼손가락에서 B4 엄지로 이어지는 손동작';
                motion.className = 'egg-piano-motion';
                picture.append(still, motion);
                piano.append(caption, picture);
                add(command, piano);
            }
            break;
        case '회의 말고 회식':
            plaza.setPicnic(on);
            break;
        }
    }
    function check() {
        const next = counts();
        if (enabled) {
            for (const command of commands) {
                const added = (next.get(command) || 0) - (previous.get(command) || 0);
                if (added > 0 && added % 2 === 1) {
                    const on = !active.has(command);
                    if (on) active.add(command);
                    else active.delete(command);
                    setEffect(command, on);
                }
            }
        }
        previous = next;
    }
    notes.addEventListener('input', event => { if (!event.isComposing) check(); });
    notes.addEventListener('compositionend', check);
    return {reset(allow) {
        for (const command of active) setEffect(command, false);
        active.clear();
        enabled = allow;
        previous = counts();
    }};
})();
