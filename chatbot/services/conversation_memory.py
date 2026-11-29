"""ذاكرة محادثات قصيرة لكل عميل. تحفظ آخر الرسائل في SQLite عبر إعادة تشغيل السيرفر."""
import sqlite3
import threading
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[2] / "logs" / "conversation_memory.sqlite3"
_LOCK = threading.RLock()
_MAX_TURNS = 8


def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.execute("""CREATE TABLE IF NOT EXISTS turns (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        user_text TEXT NOT NULL,
        bot_text TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_turns_user ON turns(user_id, id)")
    return conn


def get_history(user_id: str) -> list[tuple[str, str]]:
    if not user_id:
        return []
    with _LOCK, _connect() as conn:
        rows = conn.execute(
            "SELECT user_text, bot_text FROM turns WHERE user_id=? ORDER BY id DESC LIMIT ?",
            (user_id[:128], _MAX_TURNS),
        ).fetchall()
    return list(reversed(rows))


def remember_turn(user_id: str, user_text: str, bot_text: str) -> None:
    if not user_id or not user_text or not bot_text:
        return
    with _LOCK, _connect() as conn:
        conn.execute(
            "INSERT INTO turns(user_id, user_text, bot_text) VALUES (?, ?, ?)",
            (user_id[:128], user_text[:1000], bot_text[:2000]),
        )
        conn.execute(
            "DELETE FROM turns WHERE user_id=? AND id NOT IN "
            "(SELECT id FROM turns WHERE user_id=? ORDER BY id DESC LIMIT ?)",
            (user_id[:128], user_id[:128], _MAX_TURNS),
        )
