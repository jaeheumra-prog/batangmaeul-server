const workBoard = (() => {
    const el = id => document.getElementById(id);
    const board = el('work-board'), form = el('work-form'), dialog = el('work-dialog');
    const editor = el('work-action-form'), content = el('work-content');
    const phases = {todo:'할 일',doing:'진행 중',review:'검토 중',done:'완료'};
    const requested = new URLSearchParams(location.search).get('view') === 'work';
    let shown = requested, map = false, model, generation = 0, seq = 0, selection, busy = false;
    let chosenDay;
    let expanded = new Set(), lastRender, createId, fileKey;
    const node = (tag, value, cls) => {
        const n = document.createElement(tag);
        if (value != null) n.textContent = value;
        if (cls) n.className = cls;
        return n;
    };
    const name = id => model.members.find(m => m.id === id)?.name || '팀원';
    const message = value => { el('work-message').textContent = value; };
    const fmt = seconds => Math.floor(seconds/3600)+'시간 '+Math.floor(seconds%3600/60)+'분';
    const kstDay = date => new Date(date.getTime()+32400000).toISOString().slice(0,10);
    function button(text, fn) {
        const b = node('button',text);
        b.type = 'button'; b.onclick = fn;
        return b;
    }
    function options(select, members) {
        select.replaceChildren(...members.map(m => new Option(m.name,m.id)));
    }
    function visibility() {
        el('work-switch').hidden = false;
        el('work-switch').textContent = shown ? '회의 광장' : '작업 보드';
        el('workspace').hidden = shown;
        board.hidden = !shown;
        document.querySelector('header h1').lastChild.textContent = shown ? '팀 작업 보드' : '회의 광장';
    }
    async function refresh() {
        if (!shown) return;
        const ticket = ++seq, team = generation;
        try {
            const data = await api(endpoint('/work'));
            if (team !== generation || ticket !== seq || !shown) return;
            model = data;
            el('work-current').replaceChildren(...data.active.map(s => {
                const title = data.items.find(t => t.id === s.task)?.title || '';
                const elapsed = Math.max(0,(Date.parse(data.now)-Date.parse(s.started))/1000);
                return node('p',name(s.member_id)+' · '+title+' · '+fmt(elapsed),'work-active');
            }));
            const signature = JSON.stringify([map,data.items,data.members,data.active.map(s=>s.id),data.logs,data.attendance,
                Object.entries(data.days).map(([k,v])=>[k,Math.floor(v/60)]),kstDay(new Date(data.now))]);
            if (signature !== lastRender) { lastRender = signature; render(); }
        } catch (err) { if (team === generation) message(err.message); }
    }
    function teamChanged() {
        generation++; seq++; model=null; lastRender=null; expanded.clear(); selection=null;
        dialog.close(); form.hidden=true; content.replaceChildren(); el('work-current').replaceChildren();
        chosenDay=null; message(''); visibility(); void refresh();
    }
    function renderMap() {
        content.append(node('h2','최근 13주 · 내 출석과 작업 시간'),node('p','테두리는 출석일, 진한 녹색은 작업 시간이 긴 날이에요.'));
        const grid=node('div',null,'work-heat'), info=node('p');
        const today=kstDay(new Date(model.now));
        const start=new Date(today+'T00:00:00Z'); start.setUTCDate(start.getUTCDate()-90);
        for (let i=0;i<(start.getUTCDay()+6)%7;i++) grid.append(node('span'));
        for(let i=0;i<91;i++) {
            const d=new Date(start.getTime()+i*86400000).toISOString().slice(0,10);
            const sec=model.days[d]||0, present=model.attendance.includes(d);
            const label=d+' · '+(present?'출석':'출석 기록 없음')+' · '+fmt(sec);
            const selectDate=()=>{
                chosenDay=d;info.replaceChildren(node('strong',label));
                for(const [id,seconds] of Object.entries(model.breakdown[d]||{})){
                    const task=model.items.find(t=>t.id===Number(id));
                    info.append(node('p',(task?.title||'작업')+' · '+fmt(seconds)));
                }
            };
            const cell=button('',selectDate);
            cell.title=label; cell.setAttribute('aria-label',label);
            cell.className=(present?'attend ':'')+(sec?'w'+(sec<1800?1:sec<3600?2:sec<7200?3:4):'');
            grid.append(cell);
            if(d===(chosenDay||today)) selectDate();
        }
        content.append(grid,info);
    }
    function render() {
        content.replaceChildren();
        if(map) {renderMap();return;}
        for (const [phase,label] of Object.entries(phases)) {
            const tasks=model.items.filter(t=>t.phase===phase);
            if (!tasks.length) continue;
            content.append(node('h2',label+' · '+tasks.length));
            for(const t of tasks) {
                const box=node('details'), head=node('summary',(t.room?'모닥불 · ':'')+t.title);
                box.open=expanded.has(t.id);
                box.ontoggle=()=>{if(box.isConnected){if(box.open) expanded.add(t.id);else expanded.delete(t.id);}};
                const meta=[name(t.assignee),t.due && '기한 '+t.due,t.help && '도움 필요 · '+t.help,
                    t.starts_at && '모임 '+new Date(t.starts_at).toLocaleString('ko-KR'),t.phase==='review' && '검토 '+name(t.reviewer)].filter(Boolean);
                box.append(head,node('p',meta.join('　·　'),'work-meta'));
                if(t.criteria) box.append(node('p','완료 조건 · '+t.criteria));
                if(t.link) box.append(button('결과물 주소 복사',async()=>{try{await navigator.clipboard.writeText(t.link);message('링크를 복사했어요.');}catch{message(t.link);}}));
                const actions=node('div',null,'work-actions');
                const mine=t.assignee===model.me, reviewing=t.phase==='review', active=model.active.some(s=>s.task===t.id && s.member_id===model.me);
                const add=(text,act)=>actions.append(button(text,()=>openAction(t,act,text)));
                if(phase!=='done'){
                    if(!reviewing && (mine||t.room)) add(active?'작업 중지':t.room?'함께 시작':'오늘 작업 시작',active?'stop':'start');
                    if(mine && !reviewing){add(t.help?'도움 수정·해결':'도움 요청','help');add('검토 요청','review');}
                    if(reviewing && t.reviewer===model.me) add('수정 요청','return');
                    if(reviewing?t.reviewer===model.me:mine) add('완료','done');
                    add('기록 남기기','note');
                }
                box.append(actions);
                for(const l of model.logs.filter(l=>l.task===t.id).slice(0,12)) box.append(node('p',name(l.author)+' · '+l.note,'work-meta'));
                content.append(box);
            }
        }
        if(model.active.some(s=>s.member_id===model.me)) content.append(node('small','작업 중지를 누를 때까지 시간을 기록해요. 한 번에 최대 12시간까지 집계해요.'));
        if(!model.items.length) content.append(node('p','아직 등록된 작업이 없어요.'));
    }
    async function apply(t,action,extra={}) {
        await api(endpoint('/work/'+t.id),'POST',{action,version:t.version,...extra});
    }
    function openAction(t,action,label) {
        if(busy) return;
        if(action==='start'||action==='stop'){
            busy=true;
            apply(t,action).then(()=>message(label+'했어요.')).catch(e=>message(e.message)).finally(()=>{busy=false;void refresh();});
            return;
        }
        selection={t,action,team:generation}; fileKey=crypto.randomUUID();
        editor.reset(); editor.querySelector('h2').textContent=label+' · '+t.title;
        editor.querySelector('p').textContent='';
        const f=editor.elements;
        f.note.required=['return','note'].includes(action);
        f.note.maxLength=action==='help'?180:400;
        f.note.placeholder=action==='help'?'막힌 이유 (비우면 해결)':action==='done'?'끝낸 일 · 남은 일 · 전달할 내용':'팀원에게 전달할 내용';
        if(action==='help') f.note.value=t.help;
        for(const k of ['reviewer','link','file']) f[k].parentElement.hidden=action!=='review';
        options(f.reviewer,model.members.filter(m=>m.id!==model.me));
        dialog.showModal();
    }
    editor.onsubmit=async event=>{
        event.preventDefault(); if(busy||!selection)return;
        const {t,action,team}=selection, f=editor.elements;
        busy=true;
        try{
            const extra={note:f.note.value};
            if(action==='review'){
                extra.reviewer=Number(f.reviewer.value); extra.link=f.link.value||null;
                if(!extra.reviewer) throw Error('검토할 다른 팀원이 필요해요.');
                if(extra.link && !/^https?:\/\//i.test(extra.link)) throw Error('http 또는 https 링크를 입력하세요.');
                const file=f.file.files[0];
                if(file){
                    const response=await fetch(endpoint('/parcels?to_member_id='+extra.reviewer),{method:'POST',headers:{
                        Authorization:'Bearer '+token,'Content-Type':'application/octet-stream','X-File-Name':encodeURIComponent(file.name),'Idempotency-Key':fileKey},body:file});
                    if(!response.ok) throw Error('파일을 보내지 못했어요 ('+response.status+').');
                }
            }
            if(team!==generation)return;
            await apply(t,action,extra); dialog.close(); message('작업 보드에 반영했어요.');
        }catch(e){editor.querySelector('p').textContent=e.message;}
        finally{busy=false;void refresh();}
    };
    el('action-cancel').onclick=()=>dialog.close();
    el('work-add').onclick=()=>{
        if(!model)return;
        form.reset();createId=crypto.randomUUID();options(form.elements.assignee,model.members);
        form.elements.assignee.value=model.me; form.elements.starts.parentElement.hidden=true;
        form.hidden=false;form.elements.title.focus();
    };
    form.elements.room.onchange=()=>{form.elements.starts.parentElement.hidden=!form.elements.room.checked;};
    el('work-cancel').onclick=()=>{form.hidden=true;};
    form.onsubmit=async e=>{
        e.preventDefault();if(busy)return;
        const f=form.elements;busy=true;
        try{
            await api(endpoint('/work'),'POST',{request_id:createId,title:f.title.value.trim(),criteria:f.criteria.value,
                due:f.due.value||null,assignee:Number(f.assignee.value),room:f.room.checked,
                starts_at:f.room.checked&&f.starts.value?new Date(f.starts.value).toISOString():null});
            form.hidden=true;map=false;lastRender=null;message('등록했어요.');await refresh();
        }catch(err){message(err.message);}finally{busy=false;}
    };
    el('work-list-tab').onclick=()=>{map=false;lastRender=null;if(model) render();};
    el('work-map-tab').onclick=()=>{map=true;form.hidden=true;lastRender=null;if(model) render();};
    el('work-switch').onclick=()=>{shown=!shown;visibility();void refresh();};
    setInterval(()=>{if(shown && !document.hidden && !busy) void refresh();},10000);
    return {teamChanged};
})();
