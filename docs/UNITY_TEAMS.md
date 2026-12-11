# Unity 팀 화면 연동

[인증 안내](UNITY_AUTH.md)에 따라 로그인하고 모든 요청에 `Authorization: Bearer <access_token>`을 넣는다. JSON 본문은 UTF-8, Content-Type은 application/json이다. 로컬 기본 주소는 http://127.0.0.1:8000 이다. 다른 PC와 공유할 서버 주소는 아직 없다. [OpenAPI 계약](openapi.json)

| 화면 동작 | 요청 | 성공 응답 |
|---|---|---|
| 로그인 후 내 팀 선택 | GET /api/v1/teams | 200, 내 팀 배열. 항목 필드는 team_id, team_name, my_member_id, is_owner |
| 팀 생성 | POST /api/v1/teams · `{"team_name":"숲 마을","member_name":"솔"}` | 201, team_id, team_name, invite_code. 생성자는 첫 팀원 |
| 초대 수락 | POST /api/v1/teams/join · `{"invite_code":"<전달받은 코드>","member_name":"달"}` | 200, team_id, team_name. 같은 유효 코드로 재시도해도 기존 팀원 정보 유지 |
| 선택한 팀 명단 | GET /api/v1/teams/{team_id}/members | 200, member_id와 member_name을 담은 배열 |
| 팀장이 새 초대 코드 발급 | POST /api/v1/teams/{team_id}/invite · 본문 없음 | 200, invite_code. 이전 코드는 즉시 만료 |

팀 이름과 팀 내 이름은 앞뒤 공백을 제거한 1~50자다. member_name 생략 시 가입 아이디 표기를 사용한다. UI에서는 배열이 비었을 때 생성·참여 화면을 열고 참여 후 내 팀 목록을 다시 조회한다. 팀원을 구분하는 값은 member_id다.

초대 코드는 대소문자를 구분하는 24자 문자열이다. 생성·재발급 응답을 받으면 복사 버튼을 표시한다. 목록에서는 코드를 다시 읽을 수 없으며, 분실하면 is_owner인 사용자가 재발급한다. 원문은 분석 로그에 남기지 않는다. 한 계정이 여러 팀에 참여할 수 있다. 팀 생성자가 새 코드를 발급할 때까지 기존 코드는 계속 유효하다.

401은 로그인 갱신, 422는 입력 수정으로 처리한다. 참여 요청의 404 invalid_invite는 잘못되었거나 교체된 코드이므로 새 코드를 요청한다. 명단이나 초대 재발급 요청의 404 team_not_found는 팀 선택 화면으로 돌아간다. 403 owner_required는 팀장 권한이 필요한 작업이다.

## 팀원 상태와 실시간 연결

1. 팀을 선택하면 네이티브 Unity 클라이언트에서 `ws://127.0.0.1:8000/api/v1/teams/{team_id}/statuses/ws`에 연결한다. 핸드셰이크에 REST와 같은 Authorization: Bearer 헤더를 보낸다. HTTPS 서버에서는 wss를 사용한다.
2. 연결 직후 받는 첫 메시지로 선택한 팀의 상태 목록 전체를 그린다. 이후에도 메시지를 받을 때마다 해당 팀의 목록을 교체한다. 이전 팀을 떠날 때 소켓을 닫고 현재 선택한 team_id와 다른 메시지는 무시한다.
3. 내 상태는 `PUT /api/v1/teams/{team_id}/members/me/status`에 `{"status_code":"work"}`를 전송해 바꾼다. 성공은 200이며 내 member_id, member_name, status_code를 반환한다. 지원 코드는 work, read, meet, rest, away, offline이며 최초 값 null은 미설정이다. 연결 종료만으로 상태를 자동 변경하지 않는다.
4. 연결이 끊기면 재접속 후 첫 메시지를 적용한다. 단발 조회는 `GET /api/v1/teams/{team_id}/statuses`를 사용한다. 아래 예시는 REST 조회와 소켓 메시지 양쪽에 적용된다.

```json
{"type":"status.snapshot","team_id":1,"members":[{"member_id":7,"member_name":"솔","status_code":"work"}]}
```

서버는 연결마다 약 1초 간격으로 최신 팀 상태와 접근 권한을 읽는다. 값이 같으면 추가 메시지가 없고, 한 주기 안에 여러 번 바뀌면 최종값이 전달된다. 소켓은 수신 전용이다. REST의 401은 재로그인, 404는 팀 선택 화면으로 처리한다. 소켓 승인 전 인증·소속 실패는 HTTP 403, 연결 후 토큰 만료·권한 상실은 종료 코드 1008이다. 거부 시 REST로 인증과 팀 소속을 확인한 뒤 다시 연결한다.
