# Unity 팀 연동

운영 기본 주소는 https://13.51.242.46 이고 API 접두사는 /api/v1이다. 회원가입·로그인은 UNITY_AUTH.md, 초대와 팀 선택은 UNITY_TEAMS.md를 참고한다. 모든 팀 요청은 Bearer JWT를 사용한다. 초대 코드는 처음 팀 생성 또는 재발급 때 받는다. 이후 조회 키는 정수 team_id이다.

팀 생성 본문은 team_name, 선택적 member_name, size(2~6, 기본 5), meeting_url(HTTPS)을 받는다. 참가 요청은 /teams/join에 invite_code와 선택적 member_name을 보낸다. 빈 집 번호는 서버에서 직렬화해 배정하고 가득 차면 409를 반환한다. 기존 멤버의 재참가는 같은 멤버십을 사용한다.

## 팀별 요청

아래 경로 앞에 /api/v1/teams/{team_id}를 붙인다. 현재 필드와 입력 예시는 docs/openapi.json 및 서버 /docs에서 확인한다.

| 동작 | 메서드와 경로 | 데이터 |
|---|---|---|
| 팀 전체 조회 | GET /state | server_time, my_id, team, members, my_mail, notices, schedules, bulbs, together, parcels |
| 상태·종료 시각 | PUT /members/me/status | status_code, status_until(시간대 포함 또는 null) |
| 앱 신호 | PUT 또는 DELETE /members/me/seen | 20초마다 PUT. 종료 시 DELETE로 last_seen을 null로 설정하고, 마지막 신호가 60초를 넘으면 꺼짐 |
| 과제 모드 | PUT /members/me/focus | on |
| 엘프 꾸미기 | PUT /members/me/look | `{"elf_kind":"hood","elf_color":7}`. 종류는 santa, stripe, hood 중 하나, 색은 0~7 정수. 미선택 팀원은 /state의 members 배열에서 두 값 모두 null. 선택 필드 house_kind는 red/log/mushroom/timber이며 생략하면 기존 집을 유지 |
| 쪽지·엽서와 읽음 | POST /mail, PUT /mail/{id}/read | client_request_id, to_member_id, mail_kind, body_text(100자) |
| 공지와 확인 | POST /notices, PUT /notices/{id}/check | client_request_id, body_text(100자). 작성자는 자동 확인 |
| 일정 | POST /schedules | request_id(UUID), kind, title, start_at, duration_min. 마감 0, 회의 1 이상 |
| 공지 수정·삭제 | PATCH 또는 DELETE /notices/{id} | 작성자만. 수정 본문 body_text(1~100자). 상태 조회는 팀 공지 전체 반환 |
| 일정 수정·삭제 | PATCH 또는 DELETE /schedules/{id} | 작성자만. 수정 본문 title, start_at(시간대 포함), duration_min. 분 단위 제한 없음 |
| 회의 링크 | PUT /meeting_url | 팀원이 meeting_url(HTTP/HTTPS)을 저장. 빈 문자열로 삭제 |
| 팀 진행도 | PUT /together | seconds, meeting_seconds, all_seconds, max_members, started_at |
| 전구 | POST /bulbs | slot_start, kind, member_count. 동일 구간 중복 방지 |
| 택배 | POST /parcels?to_member_id=…, GET /parcels/{id}/download | 바이너리 본문과 파일 헤더는 UNITY_PARCELS.md 참고 |

상태 응답은 서버 시각을 본문에, 일반 HTTP 응답은 X-Server-Time 헤더에 제공한다. 전체 상태의 team.id가 팀 식별자다. 멤버별 unread는 미열람 우편 수다. my_mail에 수신자의 우편만 포함되고 제3자에게는 택배 파일 이름이 빈 문자열이다. 가입 밖의 팀은 404다. last_seen이 null이면 앱이 꺼졌거나 아직 신호를 보내지 않은 상태다. 온라인 팀원 중 ID가 가장 작은 리더만 진행도·전구를 쓸 수 있고, 교대 중 이전 리더의 쓰기는 409다.

## 다른 개발 PC에서 배포

이 저장소의 쓰기 권한을 가진 개발자는 소스를 수정하고 변경 사항을 공유할 수 있다. Lightsail 배포 담당자는 자기 SSH 키로 ubuntu 계정에 접속할 권한이 필요하다. Windows에서 OpenSSH, tar, PowerShell을 준비하고 코드 검증 후 deploy-lightsail.ps1 -KeyPath <개인키 경로>를 실행한다. 먼저 대상 호스트의 SSH 지문을 확인해 known_hosts에 등록한다. 개발용 .env는 .env.example로부터 각 PC에서 구성한다. 운영 DB와 택배 볼륨은 같은 Compose 프로젝트를 유지한다.
