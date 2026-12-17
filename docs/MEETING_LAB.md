# 옆집엘프 회의 실험실

## v0.1.8 정식판

Windows 앱에서 마을에 입장해 **회의 광장 열기 → 회의 참가**를 누른다. 팀원도 같은 마을에서 참가한다. 카메라와 마이크는 각자 켜고, 화면 공유는 공유할 창이나 탭을 선택한다. 회의 패널을 닫으면 통화가 끝난다.

운영 페이지는 https://13.51.242.46/meeting/ 이다. 기존 배포 스크립트가 팀 API와 LiveKit을 함께 배포한다. Lightsail의 IPv4 방화벽은 HTTPS 443, 미디어 UDP 7882와 TCP 7881을 허용한다. 운영 서버의 `~/elf-server/.env`에서 `GEMINI_API_KEY`와 `OPENAI_API_KEY`를 각각 설정할 수 있다. 서버에 복사한 `set-meeting-key.py`를 SSH 터미널에서 `python3 ~/elf-server/set-meeting-key.py gemini` 또는 `python3 ~/elf-server/set-meeting-key.py openai`로 실행하면 입력값이 숨겨진다. API를 다시 배포하면 설정한 서비스가 회의 메모 선택란에 활성화된다. Gemini의 기본 모델은 `gemini-3.1-flash-lite`이고, 요금 등급은 키가 속한 Google 프로젝트에 따른다.

Windows 한 대에서 로컬 FastAPI, PostgreSQL, LiveKit과 Edge 두 세션으로 팀 회의를 재현한다. Unity와 서버는 각각 experiment/team-meeting 브랜치를 사용한다.

## 회의 메모 이스터에그와 캐시 수정 (2026-12-17)

회의 광장 오른쪽 회의 메모에 `grlab`, `art&tech`, `chung-ang`, `rajaeheum`, `repiano`, `회의 말고 회식`을 한 줄에 하나씩 입력하고 **저장**을 누르면 효과가 켜진다. 같은 내용을 둔 채 **저장**을 한 번 더 누르면 꺼진다. 입력·붙여넣기·한글 조합 완료만으로는 실행하지 않는다. 여러 명령줄을 함께 저장하면 각 효과를 한 번씩 켜거나 끄고, 동일 명령이 여러 줄에 있어도 그 저장에서는 한 번만 처리한다. 일반 문장 속 단어는 명령으로 인식하지 않는다. AI 정리는 필요하지 않다. 엘프 변신과 말풍선은 회의 광장에 표시되는 엘프에 적용한다.

메모가 이 기기에 정상 저장된 뒤에만 효과를 적용한다. 저장 실패 시 효과를 유지하고 오류를 표시한다. 하단 저장 메시지에 명령별 켜짐·꺼짐도 표시한다. 마을을 바꾸거나 회의창을 다시 열면 효과를 초기화하고 저장된 메모만 복원한다. 복원된 명령도 **저장**을 눌러 실행한다. CSS·JS 버전은 `20261217-save-eggs`다.

이전 `plaza.js`가 WebView2 캐시에 남으면 새 이스터에그 스크립트가 로드되어도 활성화되지 않는 혼합 버전을 재현했다. HTML의 CSS·JS URL에 버전을 붙이고 운영 `/meeting/` 및 실험 `/lab/`의 HTML·JS·CSS에 `Cache-Control: no-cache`를 적용한다.

추가로 실제 앱 캐시에서 `sdk.js`, `sky.js`, `plaza.js`, `meeting.js`만 포함한 이전 HTML을 확인했다. 이 HTML 자체가 아직 유효한 캐시로 남으면 서버 요청이 없어 앞선 수정이 적용되지 않는다. 동일 출처 브라우저의 인증된 팀 목록 조회에 자산 버전 쿠키가 없으면 `Clear-Site-Data: "cache"`를 한 번 전송한다. 쿠키·localStorage·메모는 삭제하지 않는다. 다음 조회는 캐시 정리를 반복하지 않는다. 기존 앱은 창을 닫고 열어 3초 기다린 뒤 다시 닫고 열면 첫 열기에서 캐시가 정리되고 다음 열기에서 최신 HTML을 받는다. 새 페이지를 받은 뒤에는 CSS·JS 재검증이 계속 적용된다. [헤더 동작](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Clear-Site-Data)

`uv run --with playwright python scripts/meeting_easter_cache_smoke.py`는 독립 로컬 HTTP 서버와 가상 API 응답으로 이전 스크립트 및 HTML을 캐시에 보관한 뒤 두 문제를 재현한다. 수동 캐시 삭제 없이 복구하고 여섯 명령의 입력 후 미실행·저장 후 실행·동일 내용 재저장 후 해제, 중복 명령줄, 여러 효과 동시 적용, 일반 메모 저장, 마을 변경 및 저장 메모 복원, 저장 실패 시 효과 유지를 확인한다. DB·AI 쓰기 요청이 없고 쿠키·메모도 유지된다. `python -m pytest tests/test_meeting_cache.py -q` 2건으로 버전당 한 번만 정리, 다른 쿠키 보존, 비브라우저·다른 출처·미인증 응답 제외를 확인했다. 별도 프로필의 실제 Windows WebView2 패널에서도 운영 API의 로그인 세션 전달과 여섯 명령 토글을 확인했다. 기존 사용자 창의 복구 여부는 재열기 후 확인해야 한다.

## 실행

이 PC에서는 http://127.0.0.1:18146/lab/ 을 연다. .lab/demo.txt의 각 줄은 한 테스트 계정의 아이디와 비밀번호다. 일반 창과 InPrivate 창에 서로 다른 계정으로 로그인한 뒤 같은 마을에서 **회의 참가**를 누른다. 마이크와 카메라는 각각 켤 수 있고, **화면 공유**에서 창·화면·탭을 선택한다. 같은 공간에서 스피커 두 개를 쓸 때는 이어폰으로 소리가 되먹임되는 것을 피할 수 있다.

Unity 실험용 실행 파일은 Unity 작업 공간의 Builds/MeetingLab/ElfMeetingLab.exe다. 로그인해서 마을에 들어간 뒤 **회의 광장 열기**를 누른다. 마을 위쪽에 WebView2 회의 패널이 열리고 마을 띠는 계속 보인다. 앱이 현재 세션을 로컬 회의 페이지에 전달한다. **패널 닫기 · 통화 종료**는 장치와 회의 연결도 종료한다. 마을 띠를 잠시 접으면 패널도 숨겨지고 통화는 유지된다. 팀장은 회의실 화면에서 외부 회의 주소를 저장하거나 비울 수 있다. 기존 회의 광장은 예약된 회의 시간에 그 주소를 연다.

## 통화 중 화면

실험 마을에서 두 계정이 같은 회의에 참가했다. 왼쪽은 팀원이 공유한 테스트 발표 화면과 가상 카메라 영상이고, 오른쪽은 AI 초안을 만들기 전에 직접 입력한 회의 메모다. 아래 이미지는 Unity 마을과 WebView2 패널을 각각 캡처해 실제 창 좌표에 맞춰 합친 모습이다.

![마을 위에 회의 패널이 펼쳐진 모습](images/meeting-village.png)

[통화 버튼까지 보이는 회의 패널 전체 캡처](images/meeting-panel.png)

## 새 체크아웃에서 준비하기

Windows x64, PowerShell 7, WSL 가상 어댑터가 활성화된 Docker Desktop, uv, Edge가 필요하다. 서버 작업 공간에서 아래 명령을 순서대로 실행한다. 첫 실행은 공식 배포본과 웹 SDK를 내려받아 고정된 SHA-256으로 검사한다. 설정과 테스트 계정은 Git에서 제외한다.

```powershell
./scripts/prepare-meeting-lab.ps1
./scripts/start-meeting-lab.ps1
./.lab/venv/Scripts/python.exe scripts/meeting_lab_smoke.py
$env:ELF_TEST_POSTGRES = '1'
./.lab/venv/Scripts/python.exe -m pytest -q
```

FastAPI(18146), PostgreSQL(55473), LiveKit 입장(17880)은 루프백 주소를 사용한다. 미디어 UDP(17882)는 이 PC의 WSL 가상 어댑터에 바인딩한다. 외부 회의 서비스 계정은 필요 없다.

실험용 Unity 앱을 다시 빌드하려면 .NET SDK를 설치한 뒤 Unity 6000.6.0f1에서 배치 빌드 메서드 BatangMaeul.EditorTools.NetworkBuild.MeetingLab을 실행한다. 앱의 로컬 주소, 제품명과 시작 프로그램 항목은 실험 빌드 전용이다.

## 회의와 AI가 동작하는 경로

1. 팀원이 로그인하면 FastAPI가 기존 팀 멤버십을 확인한다. POST /api/v1/teams/{team_id}/rtc/token은 해당 팀 방에 한정된 5분짜리 입장 토큰을 발급한다. LiveKit은 연결된 참여자와 트랙의 상태를 전달한다. 통화 종료와 화면 공유 중단은 트랙 이벤트로 반영한다.
2. 브라우저가 동의를 받은 장치를 열고 카메라, 음성, 공유 영상을 별도 트랙으로 LiveKit에 발행한다. 수신자는 각 트랙을 구독한다. 이 구성은 개인 계정 없이 로컬에서 중계를 검증할 수 있다. 외부 팀 테스트에는 HTTPS 웹 주소, WSS, 네트워크에 맞춘 ICE/TURN 및 별도 미디어 서버가 필요하다. Unity에 영상을 직접 표시할 때는 Agora 등의 네이티브 SDK와 투명 창의 입력을 별도 검증한다. [LiveKit 로컬 서버](https://docs.livekit.io/transport/self-hosting/local/) · [화면 선택과 권한](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getDisplayMedia)
3. AI는 입력창에 적은 메모만 사용한다. POST /api/v1/teams/{team_id}/ai/meeting-draft가 팀 권한과 6,000자 제한을 확인하고, 서버에서 사용자가 선택한 Gemini 또는 OpenAI API를 호출한다. 한국어 요약, 결정 목록, 할 일 목록, 100자 이내 공지 초안을 검증한다. 팀당 분당 3회 제한은 이 실험의 단일 서버 프로세스 기준이다. 사용자가 공지를 수정하고 게시 버튼을 눌러야 기존 공지 API에 기록된다. 실제 호출을 사용하려면 실험용 .env에 GEMINI_API_KEY 또는 OPENAI_API_KEY를 설정하고 **로컬 API 프로세스**를 재시작한다. OPENAI_MODEL로 구조화 출력을 지원하는 모델을 선택할 수 있다. [OpenAI 구조화 출력](https://developers.openai.com/api/docs/guides/structured-outputs)
4. 다음 확장으로는 현재 팀의 공지 및 일정 ID를 인용하는 주간 브리핑, 담당자와 기한이 모호하면 빈칸으로 보여주는 일정 초안이 적합하다. 음성 전사는 참가자별 동의, 전사 중 표시 및 철회 처리까지 설계한 뒤 별도의 음성 트랙 구독자로 붙인다.

## 검증 범위

미디어 자동 검사는 서로 다른 두 인증 계정과 Edge 컨텍스트, 합성 장치를 사용한다. 마이크·카메라·화면 트랙이 수신 브라우저에서 재생되는 시각 및 영상 크기를 확인하고, 공유 중단·퇴장 후 트랙 제거도 확인한다. 같은 테스트에서 고정된 AI 응답을 사용해 편집한 공지를 실제 로컬 API에 게시한다. API 테스트는 비회원 거부, 타 팀 거부, 팀장 권한, 키 누락, 잘못된 모델 출력, 호출 한도를 검사한다.

실물 웹캠·마이크, 두 PC 간 네트워크, 6인 부하와 작은 글씨 가독성, 장치 거부·절전 복귀, 실제 모델의 한국어 품질은 별도 검증 항목이다. 이 실험에서 시스템 오디오 공유와 녹음은 제공하지 않는다.
