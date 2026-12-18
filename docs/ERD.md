# 데이터 모델 검토

근거는 개발 로그의 5쪽(개인 기본안), 6쪽(10개 테이블 ERD) 및 Phase 1 인계문이다. 12/11에 받은 바탕화면마을_DB.sql의 PostgreSQL 초안과 서버 연동 명세를 대조했다. 그림에 없는 복합 키·삭제 규칙의 실제 존재 여부는 SQL 대조가 필요하다.

## 적용된 스키마 · revision 0012

0012는 `tblmembers.house_kind`에 red, log, mushroom, timber 중 하나를 저장한다. 기존 행과 미선택 팀원은 NULL이다.

0011은 `tblmembers`에 엘프 종류(`santa`, `stripe`, `hood`)와 색상 번호(0~7)를 추가한다. 선택 전에는 두 열 모두 NULL이며 여러 팀원이 같은 색을 저장할 수 있다.

0010의 `windows_release` 한 행에는 관리자 Windows 배포 요청의 번호, 진행 상태, 대상 커밋, 버전 및 결과가 저장된다. 진행 중인 요청은 중복되지 않는다.

0008은 팀 정원과 회의 URL, 고정 집 번호, 상태 시작·종료, 과제 모드, 마지막 신호를 추가한다. 기존 집 번호는 팀별 가입 순서로 복원한다. tblschedules는 팀·작성자 복합 FK와 요청 UUID 중복 방지를 사용한다. tbltogether는 팀별 한 행이며 tblbulbs는 (team_id, slot_start)로 중복을 막는다. 원본 SQL의 tblSTATUS_LOG는 앱 로컬 기록으로 유지한다.

| tblusers 열 | PostgreSQL 제약 |
|---|---|
| user_id | INTEGER 자동 증가, PK |
| username | VARCHAR(50), NOT NULL, lower(username)에 고유 인덱스 |
| password_hash | VARCHAR(255), NOT NULL |
| is_active | BOOLEAN, NOT NULL, DEFAULT true |
| is_admin | BOOLEAN, NOT NULL, DEFAULT false. 앱 관리자 여부이며 서버에서만 지정한다. |
| created_at | TIMESTAMPTZ, NOT NULL, DEFAULT now() |

계정은 로그인 주체이며 팀에서 사용할 이름과 색상은 6쪽의 tblmembers에 둔다는 초안이다. 5쪽의 display_name은 6쪽의 member_name과 의미가 겹쳐 이번 계정 테이블에서 보류했다. 로그인과 고유 인덱스 모두 PostgreSQL lower()를 사용한다. 0001에 대소문자만 다른 계정이 있으면 0002는 트랜잭션을 중단하고 기존 계정을 보존한다. 이 경우 계정 소유자 확인 후 충돌을 해결하고 재적용한다.

0005에서 tblmail을 추가했다. (team_id, from_member_id)와 (team_id, to_member_id)가 각각 tblmembers의 팀·팀원 복합 키를 참조한다. 발신 팀원별 client_request_id는 유일하며, read_at은 수신자가 처음 열기 전까지 NULL이다.

0006에서 tblparcels에 송수신 팀원 복합 FK, 파일 이름·크기·SHA-256, 서버 저장 키, 발송·열람·만료 시각을 추가했다. sent_at이 비어 있으면 아직 전송 중이다. 만료 시 파일과 메타데이터를 함께 정리한다.

0007에서 tblnotices와 tblnotice_checks를 추가했다. 팀·팀원 복합 FK로 작성자와 확인자가 공지와 같은 팀인지 보장한다. (notice_id, member_id) 유일 제약으로 동시 확인을 한 건만 기록한다.

## 수정 ERD 초안

0003에서 tblteams와 tblmembers를 추가했다. 팀 생성자는 owner_id로 기록하고 첫 멤버십을 같은 트랜잭션에 만든다. tblmembers의 (team_id, user_id) 유일성으로 여러 팀 참여와 팀별 중복 방지를 함께 보장한다. 초대 코드는 SHA-256 해시로만 저장하며 시간 만료 없이 재발급 시 교체한다. 0004에서 tblstatus_types에 상태 코드 6개를 등록하고 tblmembers.status_code에 nullable FK를 추가했다. 기존 팀원과 새 팀원은 처음에 미설정이다. 상태는 멤버십별로 저장한다. 상태 이력 보존과 전구 집계는 후속 설계다.

```mermaid
erDiagram
    tblusers ||--o{ tblmembers : "인증 계정"
    tblteams ||--o{ tblmembers : "소속"
    tblstatus_types ||--o{ tblmembers : "현재 상태"
    tblteams ||--o| tbltogether : "전구 진행도"
    tblteams ||--o{ tblbulbs : "30분 구간"
    tblmembers ||--o{ tblmail : "발신 또는 수신"
    tblmembers ||--o{ tblparcels : "발신 또는 수신"
    tblteams ||--o{ tblnotices : "팀 공지"
    tblmembers ||--o{ tblnotices : "작성자"
    tblnotices ||--o{ tblnotice_checks : "확인"
    tblmembers ||--o{ tblnotice_checks : "확인자"
    tblteams ||--o{ tblschedules : "일정"
    tblmembers ||--o{ tblschedules : "등록자"
```

## 원본 그림에서 발견한 검토 항목

| 근거 | 위험과 제안 |
|---|---|
| 6쪽 tblmembers에는 인증 계정 FK가 없다 | user_id FK와 (team_id, user_id) 중복 방지를 검토한다. 탈퇴·재가입 시 기존 멤버십 재사용 여부를 먼저 결정한다. |
| 우편·택배는 발신·수신 팀원 FK 두 개를 가진다 | FK만으로 두 팀원의 소속이 같다는 보장이 없다. 서버가 인증 계정에서 발신자를 구하고 수신자 소속까지 확인한다. 공지·일정 작성자와 공지 확인자에도 같은 검사가 필요하다. |
| 전구의 slot_start에 UK가 표시된다 | 전역 유일이면 다른 팀의 동일 시간대 집계를 막는다. 팀별 구간당 하나라면 (team_id, slot_start)를 유일하게 한다. |
| 공지 확인은 별도 PK를 가진다 | 같은 팀원이 같은 공지를 여러 번 확인할 수 있으므로 (notice_id, member_id) 유일성과 재시도 동작을 검토한다. |
| 상태 기록에는 시작·끝 시각과 자유 입력 메모가 있다 | 종료가 시작보다 앞서는 기록 및 겹치는 열린 기록을 방지한다. 보관 기간과 조회자를 정하고 개인별 작업 시간 집계 API는 만들지 않는다. |
| 택배에는 file_name, storage_path, file_size, expires_at이 있다 | 저장 키는 서버가 생성한다. 다운로드 시 소속·수신 권한·만료를 확인하고 사용자 PC 경로를 저장하지 않는다. |
| 5쪽에는 owner_id가, 6쪽에는 invite_code 유일성만 표시된다 | 팀 관리자와 소유권 이전 정책은 미확정이다. 초대 코드를 팀 리소스 조회 권한으로 사용하지 않는다. |

## v2.0.5 팀 작업 (0013)

work_items는 마을별 담당자·기한·완료 조건·검토자·상태를 저장한다. work_sessions는 작업과 참여자를 연결하며 멤버십별 열린 세션은 하나다. work_logs는 인계 메모와 상태 변경을 기록한다. work_attendance의 키는 멤버십과 한국 날짜다. 진행 중 세션은 최대 12시간까지 집계하며 검토 요청 또는 완료 시 해당 작업 세션을 모두 종료한다.
작업 취소는 `work_items.phase = cancelled`로 기록하며 작업 목록에서 숨긴다. 진행 중인 세션은 종료하고 누적 시간은 유지한다. `work_logs.note_state`는 직접 작성한 메모의 상태(open, done, cancelled)이며 자동 이력에서는 NULL이다.

## 개인 체크리스트 (0015)

`personal_todos`는 계정과 날짜별로 할 일 제목, 체크 여부, 메모를 저장한다. 조회·수정은 로그인한 소유자에게만 허용한다. 기존 팀 작업과 별도이며 마을 상태 응답에 포함하지 않는다.
