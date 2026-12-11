# Unity 우편함 연동

팀 선택 후 해당 팀의 명단에서 받는 사람의 member_id를 선택한다. 같은 계정도 마을마다 member_id가 다르다. 공통 주소는 `/api/v1/teams/{team_id}/mail`이며 모든 요청에 로그인 시 받은 Bearer 토큰을 사용한다.

## 우편 보내기

공통 주소에 JSON을 POST한다. 발신자는 서버가 토큰과 팀 소속으로 결정한다. 두 종류 모두 본문은 최대 100자이며 줄바꿈을 사용할 수 있다. 공백만 있는 본문은 422다.

```json
{"client_request_id":"be430d6b-35bd-48e7-a3c9-4ba0495d9710","to_member_id":7,"mail_kind":"note","body_text":"회의 준비 끝났어요!"}
```

쪽지는 note, 엽서는 card다. 보내기 동작마다 Unity에서 `Guid.NewGuid().ToString()`으로 새 요청 ID를 만든다. 응답 대기 중 연결이 끊기면 **같은 ID와 같은 내용**으로 재시도한다. 최초 저장은 201, 이미 저장된 요청은 200이며 같은 mail_id를 돌려준다. 같은 ID의 수신자·종류·본문을 바꿔 보내면 409 request_id_conflict다.

## 목록 표시와 읽음 처리

| 화면 동작 | 호출 | 동작 |
|---|---|---|
| 받은함 열기 | GET 공통 주소?box=inbox | 내 수신 우편을 최신 ID부터 조회 |
| 보낸함 열기 | GET 공통 주소?box=sent | 내 발신 우편과 수신자의 읽은 시각 조회 |
| 이전 우편 더 보기 | GET 공통 주소?box=inbox&limit=30&before_id=42 | 마지막으로 표시한 mail_id보다 작은 항목 조회. limit 기본 30, 범위 1~100 |
| 받은 우편 열기 | PUT 공통 주소/{mail_id}/read | 요청 본문 없이 호출. 최초 읽은 시각을 저장. 다시 열어도 동일한 시각 반환 |

목록 응답은 배열이고, 발송과 읽음 응답은 그 배열의 항목 하나와 같은 형태다.

```json
{"mail_id":42,"team_id":1,"from_member_id":3,"to_member_id":7,"mail_kind":"note","body_text":"회의 준비 끝났어요!","sent_at":"2026-12-02T08:00:00Z","read_at":null}
```

read_at이 null이면 읽지 않은 우편이다. 목록 조회만으로는 읽음 상태가 바뀌지 않는다. 읽음 요청이 성공한 뒤 응답의 read_at을 화면에 반영한다. 보낸 사람은 보낸함을 다시 조회해 갱신한다. 기존 상태 WebSocket은 팀원 상태 전용이다.

401이면 재로그인한다. 404 team_not_found는 팀을 다시 선택하고, recipient_not_found는 명단을 새로고침한다. mail_not_found는 해당 팀·계정에서 읽음 처리할 우편이 없다는 뜻이다. 팀장도 다른 두 사람 사이의 개인 우편을 조회할 수 없다. 테스트 결과 공유 시 본문·토큰은 가린다.
