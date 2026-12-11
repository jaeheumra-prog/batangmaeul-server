-- ============================================================
-- 바탕화면 마을 · 1순위 기능용 데이터베이스 (초안)
-- 기준: PostgreSQL (Supabase에서 그대로 실행 가능)
-- 그림: 바탕화면마을_ERD.png 와 같은 내용
--
-- 원칙
--  1) 창 제목, 파일 경로, 사용 중인 앱 이름은 저장하지 않는다 (상태만 공유)
--  2) 사람별 누적 작업 시간은 따로 저장하지 않는다 (전구는 팀 단위로만)
--  3) 서버가 필요 없는 기능(엘프 이동, 과제 모드)은 테이블이 없다
-- ============================================================

-- 팀 ----------------------------------------------------------
CREATE TABLE tblTEAMS (
    team_id      SERIAL PRIMARY KEY,
    team_name    VARCHAR(40)  NOT NULL,
    invite_code  VARCHAR(12)  NOT NULL UNIQUE,          -- 팀 참여 코드 (팀 밖 사람은 못 들어옴)
    meeting_url  VARCHAR(300),                          -- 팀이 정해 둔 디스코드·미팅 링크 (회의 광장)
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- 상태 종류 (고정 목록) ------------------------------------------
CREATE TABLE tblSTATUS_TYPES (
    status_code  VARCHAR(10) PRIMARY KEY,               -- work, read, offline, meet, rest, away
    status_name  VARCHAR(20) NOT NULL,                  -- 화면에 보이는 이름
    light_color  VARCHAR(9),                            -- 집 불빛 색 (NULL = 불 꺼짐)
    icon_name    VARCHAR(20) NOT NULL,                  -- 집 위 아이콘
    is_lit       BOOLEAN     NOT NULL,                  -- 함께한 시간(전구) 계산에 넣는지
    is_manual    BOOLEAN     NOT NULL                   -- 사용자가 직접 고르는 상태인지 (컴퓨터 밖 상태)
);

INSERT INTO tblSTATUS_TYPES VALUES
    ('work',    '작업 중',          '#ffd37a', 'laptop', TRUE,  FALSE),
    ('read',    '독서 중',          '#ffd37a', 'book',   TRUE,  TRUE),
    ('offline', '오프라인 작업 중', '#ffd37a', 'pencil', TRUE,  TRUE),
    ('meet',    '회의 중',          '#b98ce0', 'talk',   TRUE,  TRUE),
    ('rest',    '쉬는 중',          '#78aee6', 'mug',    FALSE, FALSE),
    ('away',    '자리 비움',        NULL,      'chair',  FALSE, FALSE);

-- 팀원 (지금 상태를 같이 들고 있어서 마을 띠를 빠르게 그림) ---------
CREATE TABLE tblMEMBERS (
    member_id     SERIAL PRIMARY KEY,
    team_id       INT          NOT NULL REFERENCES tblTEAMS(team_id) ON DELETE CASCADE,
    member_name   VARCHAR(20)  NOT NULL,
    hat_color     VARCHAR(9)   NOT NULL,                -- 엘프 모자 색
    status_code   VARCHAR(10)  NOT NULL DEFAULT 'away' REFERENCES tblSTATUS_TYPES(status_code),
    status_since  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    status_until  TIMESTAMPTZ,                          -- '독서 중 30분'처럼 직접 고른 상태가 끝나는 시각
    focus_mode    BOOLEAN      NOT NULL DEFAULT FALSE,  -- 과제 모드 켜짐 (팀원에게는 켜짐 여부만 보임)
    last_seen_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),  -- 1분마다 '켜져 있음' 신호. 2분 넘게 없으면 꺼짐으로 표시
    UNIQUE (team_id, member_name)
);

-- 상태 기록 (전구 계산과 '어디까지 했어' 한 줄) --------------------
CREATE TABLE tblSTATUS_LOG (
    status_log_id SERIAL PRIMARY KEY,
    member_id     INT          NOT NULL REFERENCES tblMEMBERS(member_id) ON DELETE CASCADE,
    status_code   VARCHAR(10)  NOT NULL REFERENCES tblSTATUS_TYPES(status_code),
    started_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    ended_at      TIMESTAMPTZ,                          -- 진행 중이면 NULL
    source        VARCHAR(6)   NOT NULL CHECK (source IN ('auto', 'manual')),
    done_note     VARCHAR(80)                           -- 컴퓨터 밖 상태가 끝날 때 남기는 한 줄
);
CREATE INDEX idx_status_log_member ON tblSTATUS_LOG (member_id, started_at);

-- 함께한 시간 전구 (팀 단위로만) -----------------------------------
CREATE TABLE tblBULBS (
    bulb_id       SERIAL PRIMARY KEY,
    team_id       INT          NOT NULL REFERENCES tblTEAMS(team_id) ON DELETE CASCADE,
    slot_start    TIMESTAMPTZ  NOT NULL,                -- 30분 구간 시작 시각
    bulb_kind     VARCHAR(8)   NOT NULL CHECK (bulb_kind IN ('normal', 'star', 'meeting')),
    member_count  SMALLINT     NOT NULL CHECK (member_count >= 2),
    lit_at        TIMESTAMPTZ  NOT NULL DEFAULT now(),
    UNIQUE (team_id, slot_start)                        -- 같은 30분에 전구가 두 번 켜지지 않게
);

-- 쪽지·엽서 ------------------------------------------------------
CREATE TABLE tblMAIL (
    mail_id         SERIAL PRIMARY KEY,
    from_member_id  INT           NOT NULL REFERENCES tblMEMBERS(member_id) ON DELETE CASCADE,
    to_member_id    INT           NOT NULL REFERENCES tblMEMBERS(member_id) ON DELETE CASCADE,
    mail_kind       VARCHAR(4)    NOT NULL CHECK (mail_kind IN ('note', 'card')),
    body_text       VARCHAR(100)  NOT NULL,
    sent_at         TIMESTAMPTZ   NOT NULL DEFAULT now(),
    read_at         TIMESTAMPTZ                         -- NULL이면 우편함 깃발이 섬
);
CREATE INDEX idx_mail_to ON tblMAIL (to_member_id, read_at);

-- 공지 ----------------------------------------------------------
CREATE TABLE tblNOTICES (
    notice_id   SERIAL PRIMARY KEY,
    team_id     INT           NOT NULL REFERENCES tblTEAMS(team_id) ON DELETE CASCADE,
    author_id   INT           NOT NULL REFERENCES tblMEMBERS(member_id) ON DELETE CASCADE,
    body_text   VARCHAR(100)  NOT NULL,
    created_at  TIMESTAMPTZ   NOT NULL DEFAULT now()
);

-- 공지 확인 (집에 초록 체크) ---------------------------------------
CREATE TABLE tblNOTICE_CHECKS (
    notice_check_id  SERIAL PRIMARY KEY,
    notice_id        INT          NOT NULL REFERENCES tblNOTICES(notice_id) ON DELETE CASCADE,
    member_id        INT          NOT NULL REFERENCES tblMEMBERS(member_id) ON DELETE CASCADE,
    checked_at       TIMESTAMPTZ  NOT NULL DEFAULT now(),
    UNIQUE (notice_id, member_id)
);

-- 마감·회의 일정 (D-Day 알림, 회의 광장 모임) -----------------------
CREATE TABLE tblSCHEDULES (
    schedule_id    SERIAL PRIMARY KEY,
    team_id        INT          NOT NULL REFERENCES tblTEAMS(team_id) ON DELETE CASCADE,
    author_id      INT          NOT NULL REFERENCES tblMEMBERS(member_id) ON DELETE CASCADE,
    schedule_kind  VARCHAR(8)   NOT NULL CHECK (schedule_kind IN ('deadline', 'meeting')),
    title          VARCHAR(40)  NOT NULL,
    start_at       TIMESTAMPTZ  NOT NULL,               -- 마감 시각 또는 회의 시작 시각
    duration_min   SMALLINT                             -- 회의 길이(분), 마감이면 NULL
);
CREATE INDEX idx_schedules_team ON tblSCHEDULES (team_id, start_at);

-- 파일 택배 -------------------------------------------------------
CREATE TABLE tblPARCELS (
    parcel_id       SERIAL PRIMARY KEY,
    from_member_id  INT           NOT NULL REFERENCES tblMEMBERS(member_id) ON DELETE CASCADE,
    to_member_id    INT           NOT NULL REFERENCES tblMEMBERS(member_id) ON DELETE CASCADE,
    file_name       VARCHAR(120)  NOT NULL,
    file_size       BIGINT        NOT NULL CHECK (file_size > 0 AND file_size <= 52428800),  -- 50MB까지
    storage_path    VARCHAR(300)  NOT NULL,             -- 파일 저장소 안의 위치
    sent_at         TIMESTAMPTZ   NOT NULL DEFAULT now(),
    opened_at       TIMESTAMPTZ,                        -- NULL이면 받는 사람 집 앞에 상자가 보임
    expires_at      TIMESTAMPTZ   NOT NULL DEFAULT (now() + INTERVAL '7 days')  -- 지나면 파일 삭제
);
CREATE INDEX idx_parcels_to ON tblPARCELS (to_member_id, opened_at);
