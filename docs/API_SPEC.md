# 현재 API (v0.1.0)

| 메서드·경로 | HTTP | 응답 예시 |
|---|---|---|
| GET / | 200 | `{"message":"Welcome to Elf Village"}` |
| GET /health | 200 | `{"status":"ok","service":"elf-village","version":"0.1.0"}` |
| GET /health/db | 200 | `{"status":"ok","database":"connected","result":1}` |
| GET /health/db | 503 | `{"detail":"Database unavailable"}` |

세 경로는 인증 없이 호출한다. /health는 프로세스 상태를, /health/db는 SQL 실행 가능 여부를 확인한다. 계정·팀 데이터와 DB 오류 원문은 응답에서 제외한다.

회원가입·로그인·내 정보 조회의 요청 예시와 상태 코드, 세션 수명은 [Unity 인증 연동 안내](UNITY_AUTH.md)에 있다. [OpenAPI 계약](openapi.json)을 도구로 가져올 수 있다.

팀 생성·참여, 내 팀과 팀원 조회, 초대 코드 교체는 [Unity 팀 연동 안내](UNITY_TEAMS.md)를 따른다.

팀원 상태 조회·변경 REST 계약은 OpenAPI에, WebSocket 주소·헤더·메시지 예시는 [Unity 팀 연동 안내](UNITY_TEAMS.md)에 있다.

[Unity 쪽지·엽서 연동 안내](UNITY_MAIL.md)

[Unity 파일 택배 연동과 보관 정책](UNITY_PARCELS.md)

## 팀 공지

기본 경로는 `/api/v1/teams/{team_id}/notices`이며 로그인 토큰을 사용한다.

| 동작 | 요청 | 결과 |
|---|---|---|
| 게시 | POST 기본 경로 · `{"client_request_id":"<새 UUID>","body_text":"내일 회의"}` | 201. 같은 작성자가 같은 ID와 본문으로 재시도하면 200과 기존 공지, 본문이 다르면 409 |
| 팀 공지 목록 | GET 기본 경로 | 최신 ID부터 배열로 반환. limit은 기본 30, 최대 100. 다음 페이지는 before_id에 마지막 notice_id를 지정 |
| 내 확인 기록 | PUT 기본 경로/{notice_id}/check · 본문 없음 | 200 및 notice_id, member_id, checked_at. 다시 확인해도 최초 시각 유지 |

개발 기본값은 모든 팀원 작성, 본문 1~100자다. 목록의 check_count는 서로 다른 확인자 수이고 my_checked_at은 현재 팀원의 최초 확인 시각이다. 작성자는 게시와 동시에 확인자로 기록된다. 401은 재로그인, 404는 해당 팀 또는 공지에 접근할 수 없음을 뜻한다. 팀을 선택할 때마다 해당 팀의 목록을 요청한다.
