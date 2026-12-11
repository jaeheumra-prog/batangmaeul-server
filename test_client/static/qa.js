const scenarios = [
  ["계정 인증", "세 계정 가입, 대소문자 로그인, 내 정보"],
  ["팀 참여와 권한", "복수 팀, 중복 참여, 다른 팀 명단, 초대 교체"],
  ["실시간 상태", "팀원에게 전달, 다른 팀 격리, 재접속 복구"],
  ["쪽지와 엽서", "개인 우편함, 중복 전송, 최초 읽음 시각"],
  ["파일 택배", "한글 파일명, 재시도, SHA-256, 수신자 권한"],
  ["팀 공지", "게시, 동시 확인, 팀별 공개 범위"],
  ["파일 크기 경계", "52,428,800바이트 전송 및 1바이트 초과 거부"],
];
const people = ["첫 마을 생성자", "두 마을에 참여", "다른 마을의 팀원"];
const button = document.querySelector("#run");
const summary = document.querySelector("#summary");
const count = document.querySelector("#count");
const rows = scenarios.map(([title, detail]) => {
  const row = document.createElement("li");
  row.innerHTML = '<div class="line"><strong></strong><span class="tag">대기</span></div><p></p>';
  row.querySelector("strong").textContent = title;
  row.querySelector("p").textContent = detail;
  document.querySelector("#checks").append(row);
  return row;
});
const labels = people.map((role, i) => {
  const p = document.createElement("div");
  p.className = "person";
  p.innerHTML = '<span class="avatar"></span><div><strong></strong><small></small></div>';
  p.querySelector(".avatar").textContent = "ABC"[i];
  p.querySelector("strong").textContent = role;
  p.querySelector("small").textContent = "로그인 대기";
  document.querySelector("#people").append(p);
  return p.querySelector("small");
});

function check(ok, message) {
  if (!ok) throw Error(message);
}
async function api(who, route, {method = "GET", json, body, headers = {}, status = 200, binary = false} = {}) {
  const h = new Headers(headers);
  if (who?.token) h.set("Authorization", "Bearer " + who.token);
  if (json !== undefined) {
    h.set("Content-Type", "application/json");
    body = JSON.stringify(json);
  }
  const res = await fetch(route, {method, headers:h, body, cache:"no-store", signal:AbortSignal.timeout(45000)});
  check(res.status === status, method + " " + route.split("?")[0] + " · 예상 " + status + ", 응답 " + res.status);
  return binary ? res.arrayBuffer() : res.json();
}
const post = (user, path, json, status = 200) => api(user, path, {method:"POST", json, status});
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
const teams = "/api/v1/teams";

async function listen(user, team, sockets) {
  const {ticket} = await post(user, "/webqa/tickets/" + team);
  const ws = new WebSocket("ws://" + location.host + teams + "/" + team + "/statuses/ws", ["elf-qa", ticket]);
  sockets.push(ws);
  const messages = [];
  let closed = false;
  ws.onmessage = e => messages.push(JSON.parse(e.data));
  ws.onclose = () => { closed = true; };
  async function next(predicate) {
    const end = performance.now() + 6000;
    while (performance.now() < end) {
      const m = messages.find(predicate);
      if (m) return m;
      check(!closed, "상태 수신 전 소켓 종료");
      await delay(40);
    }
    throw Error("6초 안에 예상한 팀 상태를 받지 못했습니다.");
  }
  const initial = await next(m => m.team_id === team && m.type === "status.snapshot");
  return {ws, next, messages, initial, isOpen:() => ws.readyState === WebSocket.OPEN};
}

async function run() {
  button.disabled = true;
  summary.textContent = "";
  labels.forEach(e => { e.textContent = "로그인 대기"; });
  rows.forEach((row,i) => {
    row.querySelector(".tag").className = "tag";
    row.querySelector(".tag").textContent = "대기";
    row.querySelector("p").textContent = scenarios[i][1];
  });
  const runId = crypto.randomUUID().slice(0, 12);
  const [a,b,c] = ["A","B","C"].map(letter => ({name:"qa_" + runId + "_" + letter}));
  const sockets = [];
  let forest, lake, fa, lb, aid, bid;
  let passed = 0;
  const stages = [
    async () => {
      for (const [i, u] of [a,b,c].entries()) {
        const password = crypto.randomUUID();
        const profile = await post(null, "/api/v1/auth/register", {username:u.name,password}, 201);
        u.token = (await post(null, "/api/v1/auth/login", {username:u.name.toUpperCase(),password})).access_token;
        const me = await api(u, "/api/v1/users/me");
        check(me.user_id === profile.user_id && me.username === u.name, "로그인 계정 불일치");
        labels[i].textContent = u.name;
      }
      await api(null, "/api/v1/users/me", {status:401});
      return "서로 다른 세 계정으로 로그인했고, 토큰 없는 요청은 401입니다.";
    },
    async () => {
      forest = await post(a,teams,{team_name:"숲 마을",member_name:"솔"},201);
      lake = await post(c,teams,{team_name:"호수 마을",member_name:"물결"},201);
      fa = teams + "/" + forest.team_id;
      lb = teams + "/" + lake.team_id;
      const join = (user, invite_code, status = 200) => post(user,teams+"/join",{invite_code,member_name:"달"},status);
      await join(b,forest.invite_code);
      await join(b,forest.invite_code);
      const roster = await api(b,fa+"/members");
      check(roster.length === 2, "중복 멤버십");
      aid = roster.find(m=>m.member_name==="솔").member_id;
      bid = roster.find(m=>m.member_name==="달").member_id;
      const rotated = await post(c,lb+"/invite");
      await join(b,lake.invite_code,404);
      await join(b,rotated.invite_code);
      check((await api(b,teams)).length === 2 && (await api(a,teams)).length === 1, "팀 선택 목록 불일치");
      await api(a,lb+"/members",{status:404});
      return "B는 두 팀, A는 한 팀이며 A의 다른 팀 조회는 404입니다.";
    },
    async () => {
      const change = code => api(a,fa+"/members/me/status",{method:"PUT",json:{status_code:code}});
      const has = code => m => m.members.some(v=>v.member_id===aid && v.status_code===code);
      const guest = await listen(b,forest.team_id,sockets);
      const outside = await listen(c,lake.team_id,sockets);
      await change("work");
      await guest.next(has("work"));
      await delay(1250);
      check(outside.isOpen() && outside.messages.length === 1 && !outside.initial.members.some(v=>v.member_id===aid), "다른 팀 소켓 격리 실패");
      guest.ws.close();
      await change("read"); await change("rest");
      const back = await listen(b,forest.team_id,sockets);
      check(has("rest")(back.initial), "재접속 첫 상태 불일치");
      sockets.forEach(ws=>ws.close());
      return "B가 작업 중 상태를 받고 재접속 후 휴식을 복구했습니다. C에게 추가 이벤트가 없었습니다.";
    },
    async () => {
      const path = fa+"/mail";
      for (const kind of ["note","card"]) {
        const body = {client_request_id:crypto.randomUUID(),to_member_id:bid,mail_kind:kind,body_text:"브라우저 QA"};
        const mail = await post(a,path,body,201);
        check((await post(a,path,body)).mail_id === mail.mail_id, "재시도 우편 중복");
        const inbox = await api(b,path);
        check(inbox.filter(m=>m.mail_id===mail.mail_id && m.mail_kind===kind && m.read_at===null).length===1, "받은함 불일치");
        const read = path+"/"+mail.mail_id+"/read";
        await api(a,read,{method:"PUT",status:404});
        const first = await api(b,read,{method:"PUT"});
        check(first.read_at && (await api(b,read,{method:"PUT"})).read_at===first.read_at, "읽음 시각 불일치");
        check((await api(a,path+"?box=sent")).some(m=>m.mail_id===mail.mail_id && m.read_at===first.read_at), "보낸함 읽음 미반영");
      }
      await api(c,path,{status:404});
      check((await api(b,lb+"/mail")).length===0,"다른 마을에 우편 노출");
      return "쪽지·엽서 각 한 통을 전달했고, 다시 열어도 첫 읽음 시각이 유지됐습니다.";
    },
    async () => {
      const path = fa+"/parcels";
      const data = new TextEncoder().encode("옆집 엘프 브라우저 파일 QA");
      const headers = {"Content-Type":"application/octet-stream","X-File-Name":encodeURIComponent("확인.txt"),"Idempotency-Key":crypto.randomUUID()};
      const send = status => api(a,path+"?to_member_id="+bid,{method:"POST",body:data,headers,status});
      const parcel = await send(201);
      check((await send(200)).parcel_id===parcel.parcel_id, "택배 재전송 중복");
      check((await api(b,path)).some(p=>p.parcel_id===parcel.parcel_id && p.file_name==="확인.txt"), "택배 받은함 불일치");
      const link = path+"/"+parcel.parcel_id+"/download";
      await api(a,link,{status:404}); await api(c,link,{status:404});
      const received = new Uint8Array(await api(b,link,{binary:true}));
      const digest = new Uint8Array(await crypto.subtle.digest("SHA-256",received));
      const hex = [...digest].map(v=>v.toString(16).padStart(2,"0")).join("");
      check(received.length===data.length && received.every((v,i)=>v===data[i]) && hex===parcel.sha256,"파일 불일치");
      check(Date.parse(parcel.expires_at)-Date.parse(parcel.sent_at)===168*3600*1000,"7일 만료 시각 불일치");
      return "받은 파일의 원본·해시가 일치하고, 발신자와 다른 팀의 다운로드는 404입니다.";
    },
    async () => {
      const path = fa + "/notices";
      const body = {body_text:"팀 회의 안내", client_request_id:crypto.randomUUID()};
      const notice = await post(a,path,body,201);
      const replay = await post(a,path,body);
      check(replay.notice_id === notice.notice_id && notice.author_id === aid, "공지 재게시 중복");
      const list = await api(b,path);
      check(list.length === 1 && list[0].body_text === body.body_text && list[0].check_count === 1, "게시 공지 불일치");
      const mark = () => api(b,path + "/" + notice.notice_id + "/check",{method:"PUT"});
      const [first, second] = await Promise.all([mark(),mark()]);
      check(first.member_id === bid && first.checked_at && first.checked_at === second.checked_at,"최초 확인 시각 불일치");
      const mine = (await api(b,path))[0];
      const author = (await api(a,path))[0];
      check(mine.my_checked_at === first.checked_at && author.my_checked_at && author.check_count === 2,"확인 인원 불일치");
      await api(c,path,{status:404});
      check((await api(b,lb+"/notices")).length === 0, "다른 마을에 공지 노출");
      await api(b,lb+"/notices/"+notice.notice_id+"/check",{method:"PUT",status:404});
      return "B가 동시에 두 번 확인해도 한 명으로 집계됐고, 다른 팀에서는 조회·확인이 차단됐습니다.";
    },
    async () => {
      const bytes = new Uint8Array(52428801);
      const upload = (body,status) => api(a,fa+"/parcels?to_member_id="+bid,{method:"POST",body,status,
        headers:{"Content-Type":"application/octet-stream","X-File-Name":"size-qa.bin","Idempotency-Key":crypto.randomUUID()}});
      const item = await upload(bytes.subarray(0,52428800),201);
      check(item.file_size === 52428800,"허용 경계 크기 불일치");
      await upload(bytes,413);
      return "52,428,800바이트는 201, 52,428,801바이트는 413입니다.";
    },
  ];
  try {
    for (const [i, stage] of stages.entries()) {
      count.textContent = passed+" / "+stages.length+" 통과";
      const badge = rows[i].querySelector(".tag");
      badge.className = "tag busy"; badge.textContent = "실행 중";
      const detail = await stage();
      rows[i].querySelector("p").textContent = detail;
      badge.className = "tag pass"; badge.textContent = "통과"; passed++;
    }
    summary.textContent = "검증 완료 · " + new Date().toLocaleTimeString("ko-KR");
  } catch (error) {
    const row = rows[passed];
    row.querySelector(".tag").className = "tag fail"; row.querySelector(".tag").textContent = "실패";
    row.querySelector("p").textContent = error.message;
    summary.textContent = "실패 지점에서 중단했습니다. 이후 항목은 실행하지 않았습니다.";
  } finally {
    sockets.forEach(ws=>ws.close());
    count.textContent = passed+" / "+stages.length+" 통과";
    button.disabled = false; button.textContent = "다시 검증 ↗";
  }
}

button.addEventListener("click",run);
