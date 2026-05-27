"""题库数据库：本地 SQLite / 云端 PostgreSQL（DATABASE_URL）。"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any

from tiku.config import DATA_DIR, DB_PATH
from tiku.seed_data import SEED_QUESTIONS


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _use_postgres() -> bool:
    return bool(os.getenv("DATABASE_URL", "").strip())


def _pg_dsn() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return url


def _row_to_dict(row) -> dict[str, Any]:
    if row is None:
        return {}
    if isinstance(row, sqlite3.Row):
        return dict(row)
    return dict(row)


@contextmanager
def connect():
    if _use_postgres():
        import psycopg2
        import psycopg2.extras

        conn = psycopg2.connect(_pg_dsn(), connect_timeout=15)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()
    else:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()


def _execute(conn, sql: str, params=()):
    if _use_postgres():
        import psycopg2.extras

        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute(sql.replace("?", "%s"), params)
        return cur
    return conn.execute(sql, params)


def _fetchone(cur):
    row = cur.fetchone()
    return _row_to_dict(row) if row else None


def _fetchall(cur):
    return [_row_to_dict(r) for r in cur.fetchall()]


def _schema_sql() -> str:
    if _use_postgres():
        return """
            CREATE TABLE IF NOT EXISTS questions (
                id SERIAL PRIMARY KEY,
                num INTEGER,
                topic TEXT NOT NULL,
                qtype TEXT NOT NULL DEFAULT '填空',
                stem TEXT NOT NULL,
                answer TEXT NOT NULL,
                options TEXT,
                note TEXT,
                source TEXT DEFAULT 'seed',
                status TEXT NOT NULL DEFAULT 'approved',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS submissions (
                id SERIAL PRIMARY KEY,
                topic TEXT NOT NULL,
                qtype TEXT NOT NULL DEFAULT '填空',
                stem TEXT NOT NULL,
                answer TEXT NOT NULL,
                options TEXT,
                submitter TEXT,
                note TEXT,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                reviewed_at TEXT,
                review_note TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_questions_topic ON questions(topic);
            CREATE INDEX IF NOT EXISTS idx_questions_status ON questions(status);
            CREATE INDEX IF NOT EXISTS idx_submissions_status ON submissions(status);

            CREATE TABLE IF NOT EXISTS feedback (
                id SERIAL PRIMARY KEY,
                content TEXT NOT NULL,
                nickname TEXT,
                created_at TEXT NOT NULL
            );
        """
    return """
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            num INTEGER,
            topic TEXT NOT NULL,
            qtype TEXT NOT NULL DEFAULT '填空',
            stem TEXT NOT NULL,
            answer TEXT NOT NULL,
            options TEXT,
            note TEXT,
            source TEXT DEFAULT 'seed',
            status TEXT NOT NULL DEFAULT 'approved',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS submissions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL,
            qtype TEXT NOT NULL DEFAULT '填空',
            stem TEXT NOT NULL,
            answer TEXT NOT NULL,
            options TEXT,
            submitter TEXT,
            note TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL,
            reviewed_at TEXT,
            review_note TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_questions_topic ON questions(topic);
        CREATE INDEX IF NOT EXISTS idx_questions_status ON questions(status);
        CREATE INDEX IF NOT EXISTS idx_submissions_status ON submissions(status);

        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL,
            nickname TEXT,
            created_at TEXT NOT NULL
        );
    """


def init_db(force_seed: bool = False) -> None:
    with connect() as conn:
        if _use_postgres():
            _execute(conn, _schema_sql())
        else:
            conn.executescript(_schema_sql())

        cur = _execute(conn, "SELECT COUNT(*) AS c FROM questions")
        count = _fetchone(cur)["c"]
        if count == 0 or force_seed:
            if force_seed:
                _execute(conn, "DELETE FROM questions WHERE source = 'seed'")
            _seed(conn)


def _seed(conn) -> None:
    ts = _now()
    for item in SEED_QUESTIONS:
        _execute(
            conn,
            """
            INSERT INTO questions (num, topic, qtype, stem, answer, options, note, source, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'seed', 'approved', ?, ?)
            """,
            (
                item.get("num"),
                item["topic"],
                item.get("qtype", "填空"),
                item["stem"],
                item["answer"],
                item.get("options"),
                item.get("note"),
                ts,
                ts,
            ),
        )


def list_questions(topic: str | None = None, limit: int = 500) -> list[dict[str, Any]]:
    with connect() as conn:
        if topic and topic != "全部":
            cur = _execute(
                conn,
                """
                SELECT * FROM questions WHERE status = 'approved' AND topic = ?
                ORDER BY id
                LIMIT ?
                """,
                (topic, limit),
            )
        else:
            cur = _execute(
                conn,
                """
                SELECT * FROM questions WHERE status = 'approved'
                ORDER BY topic, id
                LIMIT ?
                """,
                (limit,),
            )
        return _fetchall(cur)


def add_submission(
    topic: str,
    qtype: str,
    stem: str,
    answer: str,
    options: str | None = None,
    submitter: str | None = None,
    note: str | None = None,
) -> int:
    ts = _now()
    with connect() as conn:
        if _use_postgres():
            cur = _execute(
                conn,
                """
                INSERT INTO submissions (topic, qtype, stem, answer, options, submitter, note, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)
                RETURNING id
                """,
                (topic, qtype, stem.strip(), answer.strip(), options, submitter, note, ts),
            )
            return int(_fetchone(cur)["id"])
        cur = _execute(
            conn,
            """
            INSERT INTO submissions (topic, qtype, stem, answer, options, submitter, note, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)
            """,
            (topic, qtype, stem.strip(), answer.strip(), options, submitter, note, ts),
        )
        return int(cur.lastrowid)


def list_pending_submissions() -> list[dict[str, Any]]:
    with connect() as conn:
        cur = _execute(
            conn,
            """
            SELECT * FROM submissions WHERE status = 'pending'
            ORDER BY created_at ASC
            """,
        )
        return _fetchall(cur)


def approve_submission(submission_id: int, review_note: str | None = None) -> None:
    ts = _now()
    with connect() as conn:
        cur = _execute(
            conn,
            "SELECT * FROM submissions WHERE id = ? AND status = 'pending'",
            (submission_id,),
        )
        row = _fetchone(cur)
        if not row:
            raise ValueError("提交不存在或已处理")
        _execute(
            conn,
            """
            INSERT INTO questions (num, topic, qtype, stem, answer, options, note, source, status, created_at, updated_at)
            VALUES (NULL, ?, ?, ?, ?, ?, ?, ?, 'approved', ?, ?)
            """,
            (
                row["topic"],
                row["qtype"],
                row["stem"],
                row["answer"],
                row["options"],
                row["note"],
                f"upload:{row['submitter'] or 'anonymous'}",
                ts,
                ts,
            ),
        )
        _execute(
            conn,
            """
            UPDATE submissions SET status = 'approved', reviewed_at = ?, review_note = ?
            WHERE id = ?
            """,
            (ts, review_note, submission_id),
        )


def reject_submission(submission_id: int, review_note: str | None = None) -> None:
    ts = _now()
    with connect() as conn:
        _execute(
            conn,
            """
            UPDATE submissions SET status = 'rejected', reviewed_at = ?, review_note = ?
            WHERE id = ? AND status = 'pending'
            """,
            (ts, review_note, submission_id),
        )


def get_question(question_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        cur = _execute(
            conn,
            "SELECT * FROM questions WHERE id = ? AND status = 'approved'",
            (question_id,),
        )
        return _fetchone(cur)


def update_question(
    question_id: int,
    *,
    topic: str,
    qtype: str,
    stem: str,
    answer: str,
    options: str | None = None,
    note: str | None = None,
) -> None:
    ts = _now()
    with connect() as conn:
        cur = _execute(
            conn,
            "SELECT id FROM questions WHERE id = ? AND status = 'approved'",
            (question_id,),
        )
        if not _fetchone(cur):
            raise ValueError("题目不存在")
        _execute(
            conn,
            """
            UPDATE questions
            SET topic = ?, qtype = ?, stem = ?, answer = ?, options = ?, note = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                topic,
                qtype,
                stem.strip(),
                answer.strip(),
                options,
                note,
                ts,
                question_id,
            ),
        )


def delete_question(question_id: int) -> None:
    with connect() as conn:
        cur = _execute(
            conn,
            "DELETE FROM questions WHERE id = ? AND status = 'approved'",
            (question_id,),
        )
        if _use_postgres():
            deleted = cur.rowcount
        else:
            deleted = cur.rowcount
        if not deleted:
            raise ValueError("题目不存在或已删除")


def insert_question_admin(
    *,
    topic: str,
    qtype: str,
    stem: str,
    answer: str,
    options: str | None = None,
    note: str | None = None,
) -> int:
    ts = _now()
    with connect() as conn:
        if _use_postgres():
            cur = _execute(
                conn,
                """
                INSERT INTO questions (num, topic, qtype, stem, answer, options, note, source, status, created_at, updated_at)
                VALUES (NULL, ?, ?, ?, ?, ?, ?, 'admin', 'approved', ?, ?)
                RETURNING id
                """,
                (topic, qtype, stem.strip(), answer.strip(), options, note, ts, ts),
            )
            return int(_fetchone(cur)["id"])
        cur = _execute(
            conn,
            """
            INSERT INTO questions (num, topic, qtype, stem, answer, options, note, source, status, created_at, updated_at)
            VALUES (NULL, ?, ?, ?, ?, ?, ?, 'admin', 'approved', ?, ?)
            """,
            (topic, qtype, stem.strip(), answer.strip(), options, note, ts, ts),
        )
        return int(cur.lastrowid)


def search_questions_admin(keyword: str = "", topic: str | None = None, limit: int = 500) -> list[dict[str, Any]]:
    """管理员：按专题/关键词列出题目（含数据库 id）。"""
    keyword = keyword.strip()
    with connect() as conn:
        if topic and topic != "全部":
            if keyword:
                like = f"%{keyword}%"
                cur = _execute(
                    conn,
                    """
                    SELECT * FROM questions WHERE status = 'approved' AND topic = ?
                    AND (stem LIKE ? OR answer LIKE ? OR COALESCE(note, '') LIKE ?)
                    ORDER BY id LIMIT ?
                    """,
                    (topic, like, like, like, limit),
                )
            else:
                cur = _execute(
                    conn,
                    """
                    SELECT * FROM questions WHERE status = 'approved' AND topic = ?
                    ORDER BY id LIMIT ?
                    """,
                    (topic, limit),
                )
        elif keyword:
            like = f"%{keyword}%"
            cur = _execute(
                conn,
                """
                SELECT * FROM questions WHERE status = 'approved'
                AND (stem LIKE ? OR answer LIKE ? OR COALESCE(note, '') LIKE ?)
                ORDER BY topic, id LIMIT ?
                """,
                (like, like, like, limit),
            )
        else:
            cur = _execute(
                conn,
                """
                SELECT * FROM questions WHERE status = 'approved'
                ORDER BY topic, id LIMIT ?
                """,
                (limit,),
            )
        return _fetchall(cur)


def stats() -> dict[str, int]:
    with connect() as conn:
        cur = _execute(conn, "SELECT COUNT(*) AS c FROM questions WHERE status = 'approved'")
        approved = _fetchone(cur)["c"]
        cur = _execute(conn, "SELECT COUNT(*) AS c FROM submissions WHERE status = 'pending'")
        pending = _fetchone(cur)["c"]
        cur = _execute(conn, "SELECT COUNT(*) AS c FROM feedback")
        feedback = _fetchone(cur)["c"]
        return {"approved": approved, "pending": pending, "feedback": feedback}


def add_feedback(content: str, nickname: str | None = None) -> int:
    ts = _now()
    with connect() as conn:
        if _use_postgres():
            cur = _execute(
                conn,
                """
                INSERT INTO feedback (content, nickname, created_at)
                VALUES (?, ?, ?)
                RETURNING id
                """,
                (content.strip(), nickname or None, ts),
            )
            return _fetchone(cur)["id"]
        cur = _execute(
            conn,
            "INSERT INTO feedback (content, nickname, created_at) VALUES (?, ?, ?)",
            (content.strip(), nickname or None, ts),
        )
        return cur.lastrowid


def list_feedback(limit: int = 100) -> list[dict[str, Any]]:
    with connect() as conn:
        cur = _execute(
            conn,
            "SELECT * FROM feedback ORDER BY id DESC LIMIT ?",
            (limit,),
        )
        return _fetchall(cur)


def delete_feedback(feedback_id: int) -> None:
    with connect() as conn:
        cur = _execute(conn, "DELETE FROM feedback WHERE id = ?", (feedback_id,))
        if _use_postgres():
            deleted = cur.rowcount
        else:
            deleted = cur.rowcount
        if not deleted:
            raise ValueError(f"留言 #{feedback_id} 不存在")


def db_mode() -> str:
    return "postgresql" if _use_postgres() else "sqlite"
