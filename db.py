import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "tasks.db"


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = _connect()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                owner TEXT,
                due_date TEXT,
                priority TEXT,
                created_at TEXT,
                session_id TEXT
            )
            """
        )
        # Older databases were created without session_id: add it once.
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(tasks)")]
        if "session_id" not in cols:
            conn.execute("ALTER TABLE tasks ADD COLUMN session_id TEXT")
        conn.commit()
    finally:
        conn.close()


def add_task(task: dict, session_id: str) -> int:
    conn = _connect()
    try:
        cur = conn.execute(
            "INSERT INTO tasks (title, owner, due_date, priority, created_at, session_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                task["title"],
                task.get("owner"),
                task.get("due_date"),
                task.get("priority"),
                task.get("created_at"),
                session_id,
            ),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def list_tasks(session_id: str) -> list[dict]:
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT * FROM tasks WHERE session_id = ? ORDER BY id DESC", (session_id,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def clear_tasks(session_id: str) -> None:
    conn = _connect()
    try:
        conn.execute("DELETE FROM tasks WHERE session_id = ?", (session_id,))
        conn.commit()
    finally:
        conn.close()