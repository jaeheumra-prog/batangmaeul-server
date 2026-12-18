"""Team work board, attendance and timed sessions."""
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""CREATE TABLE work_items (
	id SERIAL NOT NULL,
	team_id INTEGER NOT NULL,
	creator INTEGER NOT NULL,
	request_id UUID NOT NULL,
	assignee INTEGER NOT NULL,
	reviewer INTEGER,
	title VARCHAR(80) NOT NULL,
	criteria VARCHAR(400) NOT NULL,
	due DATE,
	starts_at TIMESTAMP WITH TIME ZONE,
	room BOOLEAN NOT NULL,
	phase VARCHAR(12) NOT NULL,
	help VARCHAR(180) NOT NULL,
	link VARCHAR(1000) NOT NULL,
	version INTEGER NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (creator, request_id),
	FOREIGN KEY(team_id) REFERENCES tblteams (team_id),
	FOREIGN KEY(creator) REFERENCES tblmembers (member_id),
	FOREIGN KEY(assignee) REFERENCES tblmembers (member_id),
	FOREIGN KEY(reviewer) REFERENCES tblmembers (member_id)
)""")
    op.execute("""CREATE INDEX ix_work_items_team_id ON work_items (team_id)""")
    op.execute("""CREATE TABLE work_sessions (
	id SERIAL NOT NULL,
	task INTEGER NOT NULL,
	member_id INTEGER NOT NULL,
	started TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	ended TIMESTAMP WITH TIME ZONE,
	PRIMARY KEY (id),
	FOREIGN KEY(task) REFERENCES work_items (id),
	FOREIGN KEY(member_id) REFERENCES tblmembers (member_id)
)""")
    op.execute("""CREATE INDEX ix_work_sessions_member_id ON work_sessions (member_id)""")
    op.execute("""CREATE INDEX ix_work_sessions_task ON work_sessions (task)""")
    op.execute("""CREATE UNIQUE INDEX uq_work_session_open ON work_sessions (member_id) WHERE ended IS NULL""")
    op.execute("""CREATE TABLE work_logs (
	id SERIAL NOT NULL,
	task INTEGER NOT NULL,
	author INTEGER NOT NULL,
	note VARCHAR(650) NOT NULL,
	at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(task) REFERENCES work_items (id),
	FOREIGN KEY(author) REFERENCES tblmembers (member_id)
)""")
    op.execute("""CREATE INDEX ix_work_logs_task ON work_logs (task)""")
    op.execute("""CREATE TABLE work_attendance (
	member_id INTEGER NOT NULL,
	day DATE NOT NULL,
	PRIMARY KEY (member_id, day),
	FOREIGN KEY(member_id) REFERENCES tblmembers (member_id)
)""")


def downgrade():
    for table in ("work_attendance", "work_logs", "work_sessions", "work_items"):
        op.drop_table(table)
