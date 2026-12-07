"""SQLite log of every interaction. Questions are stored already redacted.

On Streamlit Community Cloud the filesystem is reset on redeploy/restart, so the log
is a demo of the staff-escalation workflow, not durable storage. Point AIDDESK_DATA_DIR
at a persistent volume (or swap this module for Supabase/Postgres) for anything real.
"""
from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS interactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    question TEXT NOT NULL,
    status TEXT NOT NULL,            -- answered | handoff | referred
    reason TEXT,                     -- low_retrieval | model_unsure | account_specific | referral | thumbs_down
    office TEXT,
    top_score REAL,
    mode TEXT,
    feedback INTEGER,                -- 1 helpful, 0 not helpful, NULL none
    resolved INTEGER NOT NULL DEFAULT 0,
    staff_note TEXT
);
"""


class Log:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._conn()) as c, c:
            c.executescript(SCHEMA)

    def _conn(self) -> sqlite3.Connection:
        c = sqlite3.connect(self.path)
        c.row_factory = sqlite3.Row
        return c

    def record(self, result) -> int:
        office = result.handoff_office or (result.referrals[0] if result.referrals else None)
        with closing(self._conn()) as c, c:
            cur = c.execute(
                "INSERT INTO interactions (ts, question, status, reason, office, top_score, mode) "
                "VALUES (?,?,?,?,?,?,?)",
                (datetime.now(timezone.utc).isoformat(timespec="seconds"), result.question, result.status,
                 result.handoff_reason, office.name if office else None, round(result.top_score, 4), result.mode),
            )
            return int(cur.lastrowid)

    def feedback(self, row_id: int, helpful: bool) -> None:
        with closing(self._conn()) as c, c:
            if helpful:
                c.execute("UPDATE interactions SET feedback=1 WHERE id=?", (row_id,))
            else:  # an answer the student found unhelpful becomes a staff escalation too
                c.execute("UPDATE interactions SET feedback=0, reason=COALESCE(reason,'thumbs_down') WHERE id=?",
                          (row_id,))

    def rows(self) -> list[dict]:
        with closing(self._conn()) as c:
            return [dict(r) for r in c.execute("SELECT * FROM interactions ORDER BY id DESC")]

    def update(self, row_id: int, resolved: bool, note: str | None) -> None:
        with closing(self._conn()) as c, c:
            c.execute("UPDATE interactions SET resolved=?, staff_note=? WHERE id=?", (int(resolved), note, row_id))

    def clear(self) -> None:
        with closing(self._conn()) as c, c:
            c.execute("DELETE FROM interactions")
