# Unity 파일 택배 연동

선택한 팀의 공통 주소는 `/api/v1/teams/{team_id}/parcels`다. 모든 요청에 로그인 토큰을 Authorization: Bearer 헤더로 전달한다.

## 보내기

`POST /api/v1/teams/{team_id}/parcels?to_member_id=7`에 파일 바이트를 요청 본문으로 보내고 다음 헤더를 설정한다. to_member_id는 현재 마을 명단에서 선택한 수신자의 member_id다.

| 헤더 | 값 |
|---|---|
| Content-Type | application/octet-stream |
| X-File-Name | 파일 이름만 UTF-8로 퍼센트 인코딩. 예를 들어 자료.txt는 %EC%9E%90%EB%A3%8C.txt |
| Idempotency-Key | 한 번의 보내기 동작에 UUID 하나. 네트워크 재시도 시 같은 UUID 사용 |

Unity 데스크톱의 UploadHandlerFile로 디스크 파일을 본문으로 전송할 수 있다. X-File-Name은 `Uri.EscapeDataString(Path.GetFileName(localPath))`으로 만든다. 헤더에는 사용자 PC의 경로가 들어가지 않도록 한다. 파일 이름은 최대 180자다. Windows 예약 이름, 경로 구분자, 제어 문자 등은 422다.

파일 하나는 0~52,428,800바이트까지다. Unity에서 파일 길이를 먼저 확인하고, 서버의 413 응답도 표시한다. 전송 완료 응답은 201이다. 응답을 못 받으면 원래 수신자·이름·파일·UUID 그대로 재전송한다. 보관 중 동일 요청은 200과 같은 parcel_id, 같은 UUID의 다른 내용은 409 request_id_conflict다. 응답의 sent_at부터 expires_at까지는 정확히 7일이다.

## 받은함과 다운로드

| 기능 | 호출 | 응답 |
|---|---|---|
| 받은 택배 | GET 공통 주소?box=inbox | 내게 온 유효한 택배 배열 |
| 보낸 택배 | GET 공통 주소?box=sent | 내가 보낸 유효한 택배 배열 |
| 이전 항목 | GET 공통 주소?box=inbox&before_id=42&limit=30 | 지정한 ID보다 작은 항목을 최신순으로 조회. limit 기본 30, 최대 100 |
| 파일 받기 | GET 공통 주소/{parcel_id}/download | 수신자에게만 200과 원본 바이트 반환 |

발송 및 목록 항목에는 parcel_id, team_id, from_member_id, to_member_id, file_name, file_size, sha256, sent_at, expires_at, opened_at이 있다. opened_at은 최초 다운로드 요청을 수락한 시각이다. Unity에서 다운로드 완료를 표시할 때는 실제 요청 성공과 파일 크기·SHA-256을 확인한다. 중간 실패 시 임시 다운로드를 정리하고 다시 받는다.

401이면 재로그인하고, 수신자 선택 시 404 recipient_not_found가 오면 팀 명단을 새로고침한다. 다운로드 시 404 parcel_not_found는 해당 계정·팀에 내려받을 유효한 택배가 없다는 뜻이다. 만료 시 목록에서 사라지고 새 다운로드도 차단된다. 다른 마을로 전환하면 그 마을의 목록을 다시 요청한다.

## 로컬 보관과 정리

파일은 서버의 storage/parcels 아래 서버가 생성한 UUID 이름으로 보관한다. 디렉터리를 정적 파일로 제공하지 않는다. 서버 시작 시와 실행 중 약 60초마다 만료 건을 조회해 파일과 DB 행을 삭제한다. 서버 중단 중 만료된 건은 재시작 시 정리한다. 열린 파일 등으로 삭제에 실패하면 다음 주기에 재시도한다. 원본 파일은 앱에서 미리보기·실행하지 않고 사용자가 지정한 위치에 저장한다.
