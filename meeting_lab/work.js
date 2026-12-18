const workBoard = (() => {
    const byId = id => document.getElementById(id);
    const board = byId('work-board');
    const form = byId('add-todo');
    const input = form.querySelector('input');
    const list = byId('todo-list');
    const days = byId('calendar-days');
    const params = new URLSearchParams(location.search);
    const workOnly = params.get('station') === 'work';
    const base = '/api/v1/me/checklist';
    const today = () => new Date(Date.now() + 9 * 3600000).toISOString().slice(0, 10);
    const dateLabel = new Intl.DateTimeFormat('ko-KR', {month:'long', day:'numeric', weekday:'long', timeZone:'UTC'});
    const drafts = new Map();
    const pendingCreates = new Map();
    let shown = workOnly || params.get('view') === 'work';
    let day = today(), rows = [], loadedMonth = '', request = 0, saving = false, editing = null;
    const month = () => day.slice(0, 7);
    const notify = text => { byId('todo-message').textContent = text; };
    function element(tag, text) {
        const node = document.createElement(tag);
        if (text != null) node.textContent = text;
        return node;
    }
    function button(text, click) {
        const node = element('button', text);
        node.type = 'button';
        node.onclick = click;
        return node;
    }
    function renderCalendar() {
        const first = new Date(month() + '-01T00:00:00Z');
        const end = new Date(first);
        end.setUTCMonth(end.getUTCMonth() + 1, 0);
        byId('month-name').textContent = first.getUTCFullYear() + '년 ' + (first.getUTCMonth()+1) + '월';
        days.replaceChildren();
        for (let i = 0; i < first.getUTCDay(); i++) days.append(element('span'));
        const counts = new Map();
        for (const row of rows) counts.set(row.day, (counts.get(row.day) || 0) + 1);
        for (let n = 1; n <= end.getUTCDate(); n++) {
            const key = month() + '-' + String(n).padStart(2, '0');
            const cell = button(n, () => selectDay(key));
            cell.dataset.day = key;
            cell.setAttribute('aria-pressed', String(key === day));
            cell.setAttribute('aria-label', key + (counts.has(key) ? ' · 할 일 ' + counts.get(key) + '개' : ''));
            if (key === today()) cell.setAttribute('aria-current','date');
            if (counts.has(key)) cell.classList.add('has-todos');
            days.append(cell);
        }
    }
    function renderList() {
        const items = rows.filter(row => row.day === day);
        byId('chosen-day').textContent = dateLabel.format(new Date(day + 'T00:00:00Z'));
        byId('todo-count').textContent = items.length ? '완료 ' + items.filter(t => t.done).length + ' / ' + items.length : '';
        list.replaceChildren();
        if (!items.length && loadedMonth === month()) list.append(element('li','이날의 할 일이 없어요.'));
        for (const item of items) {
            const row = element('li');
            const label = element('label');
            const check = element('input');
            check.type = 'checkbox';
            check.checked = item.done;
            check.onchange = () => save(item, {done:check.checked});
            label.append(check, element(item.done ? 's' : 'span', item.title));
            row.append(label);
            if (editing === item.id) {
                const field = element('textarea');
                field.setAttribute('aria-label', item.title + ' 메모');
                field.maxLength = 1000;
                field.rows = 2;
                field.value = drafts.get(item.id) ?? item.memo;
                field.oninput = () => drafts.set(item.id, field.value);
                const actions = element('div');
                actions.className = 'memo-buttons';
                actions.append(button('저장', () => save(item, {memo:field.value})),
                    button('취소', () => {drafts.delete(item.id); editing = null; renderList();}));
                row.append(field, actions);
            } else {
                if (item.memo) row.append(element('p',item.memo));
                const edit = button(item.memo ? '메모 수정' : '메모 추가', () => {
                    editing = item.id;
                    renderList();
                    list.querySelector('textarea').focus();
                });
                edit.className = 'memo-link';
                row.append(edit);
            }
            list.append(row);
        }
    }
    async function refresh() {
        const seq = ++request;
        const current = month();
        try {
            const data = await api(base + '?month=' + current + '-01');
            if (seq !== request || current !== month() || !shown) return;
            rows = data;
            loadedMonth = current;
            renderCalendar();
            renderList();
        } catch (err) {
            if (seq === request) notify(err.message);
        }
    }
    function selectDay(next) {
        if (saving || next === day) return;
        const changedMonth = next.slice(0,7) !== month();
        drafts.set(day, input.value);
        day = next;
        input.value = drafts.get(day) || '';
        editing = null;
        notify('');
        if (changedMonth) { rows = []; loadedMonth = ''; }
        renderCalendar();
        renderList();
        if (changedMonth || loadedMonth !== month()) void refresh();
    }
    function moveMonth(amount) {
        const first = new Date(month() + '-01T00:00:00Z');
        first.setUTCMonth(first.getUTCMonth() + amount);
        selectDay(first.toISOString().slice(0,10));
    }
    async function save(item, changes) {
        if (saving) return;
        saving = true;
        board.inert = true;
        notify('');
        try {
            await api(base + '/' + item.id, 'PATCH', {version:item.version, ...changes});
            if ('memo' in changes) { drafts.delete(item.id); editing = null; }
        } catch (err) { notify(err.message); }
        finally {
            await refresh();
            saving = false;
            board.inert = false;
        }
    }
    form.onsubmit = async event => {
        event.preventDefault();
        const title = input.value.trim();
        if (!title || saving) return;
        saving = true;
        board.inert = true;
        notify('');
        let entry = pendingCreates.get(day);
        if (!entry || entry.title !== title) {
            entry = {day, title, request_id:crypto.randomUUID()};
            pendingCreates.set(day,entry);
        }
        try {
            await api(base,'POST',entry);
            pendingCreates.delete(day);
            drafts.delete(day);
            input.value = '';
        } catch (err) { notify(err.message); }
        finally {
            await refresh();
            saving = false;
            board.inert = false;
            input.focus();
        }
    };
    function teamChanged() {
        board.hidden = !shown;
        byId('workspace').hidden = shown;
        byId('village-picker').hidden = shown;
        const toggle = byId('work-switch');
        toggle.hidden = workOnly || params.get('station') === 'meeting';
        toggle.textContent = shown ? '회의 광장' : '작업대';
        document.querySelector('header h1').lastChild.textContent = shown ? '작업대' : '회의 광장';
        if (shown) { document.title = '옆집엘프 · 내 체크리스트'; renderCalendar(); renderList(); void refresh(); }
        else document.title = '옆집엘프 · 회의 광장';
    }
    byId('work-switch').onclick = () => { shown = !shown; teamChanged(); };
    byId('prev-month').onclick = () => moveMonth(-1);
    byId('next-month').onclick = () => moveMonth(1);
    byId('goto-today').onclick = () => selectDay(today());
    window.addEventListener('focus', () => { if (shown && !board.hidden && !saving && editing === null) void refresh(); });
    return {teamChanged, workOnly};
})();
