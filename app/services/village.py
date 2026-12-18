from fastapi import HTTPException
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import Member


def authored_row(db: Session, member: Member, id_column, item_id: int):
    model = id_column.class_
    row = db.scalar(select(model).where(model.team_id == member.team_id, id_column == item_id).with_for_update())
    if row is None:
        raise HTTPException(404, detail="item_not_found")
    if row.author_id != member.member_id:
        raise HTTPException(403, detail="author_required")
    return row


# One PostgreSQL statement keeps the badge counts and their source rows in the same snapshot.
STATE = text("""
SELECT jsonb_build_object(
    'server_time', now(), 'my_id', :viewer,
    'team', jsonb_build_object('id', t.team_id, 'name', t.team_name, 'size', t.size, 'meeting_url', t.meeting_url,
                               'supports_meeting_url_update', true),
    'members', (SELECT jsonb_agg(to_jsonb(m) ORDER BY slot) FROM (
        SELECT member_id AS id, member_name AS name, slot, coalesce(status_code, 'away') AS status,
               active.title AS work_title, active.help AS work_help, active.room AS work_room, active.started AS work_since,
               status_since, status_until, focus_mode, last_seen, elf_kind, elf_color, house_kind,
               (SELECT count(*) FROM tblmail WHERE to_member_id = member_id AND read_at IS NULL) AS unread
        FROM tblmembers LEFT JOIN LATERAL (
            SELECT w.title, w.help, w.room, s.started FROM work_sessions s JOIN work_items w ON w.id=s.task
            WHERE s.member_id=tblmembers.member_id AND s.ended IS NULL AND s.started > now()-interval '12 hours'
        ) active ON true WHERE team_id = t.team_id) m),
    'my_mail', coalesce((SELECT jsonb_agg(to_jsonb(m) ORDER BY id) FROM (
        SELECT mail_id AS id, from_member_id AS from_id, to_member_id AS to_id, mail_kind AS kind,
               body_text AS text, sent_at, read_at FROM tblmail WHERE to_member_id = :viewer) m), '[]'),
    'notices', coalesce((SELECT jsonb_agg(to_jsonb(n) ORDER BY id) FROM (
        SELECT notice_id AS id, author_id, body_text AS text, created_at,
               ARRAY(SELECT member_id FROM tblnotice_checks c WHERE c.notice_id = n.notice_id ORDER BY member_id) AS checked_by
        FROM tblnotices n WHERE team_id = t.team_id) n), '[]'),
    'schedules', coalesce((SELECT jsonb_agg(to_jsonb(s) - 'team_id' - 'request_id' ORDER BY start_at, id)
        FROM tblschedules s WHERE team_id = t.team_id), '[]'),
    'bulbs', coalesce((SELECT jsonb_agg(to_jsonb(b) - 'team_id' ORDER BY id)
        FROM tblbulbs b WHERE team_id = t.team_id), '[]'),
    'together', coalesce((SELECT to_jsonb(p) - 'team_id' FROM tbltogether p WHERE team_id = t.team_id),
        jsonb_build_object('seconds',0,'meeting_seconds',0,'all_seconds',0,'max_members',0,'started_at',null,'updated_by',null,'updated_at',null)),
    'parcels', coalesce((SELECT jsonb_agg(to_jsonb(p) ORDER BY id) FROM (
        SELECT parcel_id AS id, from_member_id AS from_id, to_member_id AS to_id,
               CASE WHEN to_member_id = :viewer THEN file_name ELSE '' END AS file_name, file_size, sent_at, opened_at
        FROM tblparcels WHERE team_id = t.team_id AND sent_at IS NOT NULL AND expires_at > now()) p), '[]')
)
FROM tblteams t JOIN tblmembers viewer ON viewer.team_id = t.team_id
WHERE t.team_id = :team_id AND viewer.member_id = :viewer
""")
