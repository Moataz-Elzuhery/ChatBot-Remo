# قاعدة بيانات SQLite: بتسجل الأسئلة اللي البوت معرفش يرد عليها،
# وبتجمع الأسئلة المتشابهة في مجموعات (clusters) علشان المسؤول يشوف الأكتر تكراراً.
import json
import sqlite3
import threading
from contextlib import closing
from datetime import datetime

from chatbot.config import BASE_DIR, LOG_UNANSWERED
from chatbot.services.menu_search import tokenize

DB_FILE = BASE_DIR / "logs" / "chatbot.db"
SIMILARITY_LIMIT = 0.6      # لو تشابه السؤال مع مجموعة أكبر من الرقم ده، بيتضم ليها
_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS clusters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    label TEXT NOT NULL,                    -- أول صيغة للسؤال، بتمثل المجموعة
    tokens TEXT NOT NULL,                   -- كلمات المجموعة (JSON) للمقارنة
    count INTEGER NOT NULL DEFAULT 1,       -- كام مرة اتسأل
    status TEXT NOT NULL DEFAULT 'open',    -- open / answered / ignored
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cluster_id INTEGER NOT NULL REFERENCES clusters(id),
    ts TEXT NOT NULL,
    channel TEXT NOT NULL,
    user TEXT NOT NULL,
    text TEXT NOT NULL,
    reason TEXT NOT NULL
);
"""


def connect():
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_FILE, timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def split_user(user_id):
    """user_id بيبدأ باسم القناة: wa:2010.. أو app:abc أو web:xyz"""
    for prefix, channel in (("wa:", "whatsapp"), ("app:", "app"), ("web:", "web")):
        if user_id.startswith(prefix):
            return channel, user_id[len(prefix):]
    return "web", user_id


def similarity(a, b):
    """تشابه مجموعتين كلمات: 1 = نفس الكلمات، 0 = مفيش حاجة مشتركة."""
    a, b = set(a), set(b)
    if not a or not b:
        return 0.0
    common = len(a & b)
    score = common / len(a | b)
    if min(len(a), len(b)) >= 2:                 # سؤال قصير جوه سؤال أطول = تشابه عالي
        score = max(score, 0.9 * common / min(len(a), len(b)))
    return score


def record_question(text, reason, user_id="local"):
    """بيسجل السؤال ويحطه في أقرب مجموعة (أو يعمل مجموعة جديدة). بيرجع رقم المجموعة."""
    if not LOG_UNANSWERED:
        return None
    channel, who = split_user(user_id)
    tokens = tokenize(text) or [text.strip()]
    now = datetime.now().isoformat(timespec="seconds")

    with _lock, closing(connect()) as db:
        best_id, best_score = None, 0.0
        for row in db.execute("SELECT id, tokens FROM clusters"):
            score = similarity(tokens, json.loads(row["tokens"]))
            if score > best_score:
                best_id, best_score = row["id"], score

        if best_id is not None and best_score >= SIMILARITY_LIMIT:
            db.execute("UPDATE clusters SET count = count + 1, last_seen = ? WHERE id = ?", (now, best_id))
            cluster_id = best_id
        else:
            cursor = db.execute(
                "INSERT INTO clusters (label, tokens, first_seen, last_seen) VALUES (?, ?, ?, ?)",
                (text.strip(), json.dumps(tokens, ensure_ascii=False), now, now),
            )
            cluster_id = cursor.lastrowid

        db.execute(
            "INSERT INTO questions (cluster_id, ts, channel, user, text, reason) VALUES (?, ?, ?, ?, ?, ?)",
            (cluster_id, now, channel, who, text.strip(), reason),
        )
        db.commit()
        return cluster_id


def top_clusters(limit=20, status="open"):
    """أكتر المجموعات تكراراً (للداشبورد)."""
    with closing(connect()) as db:
        rows = db.execute(
            "SELECT id, label, count, last_seen FROM clusters WHERE status = ? "
            "ORDER BY count DESC, last_seen DESC LIMIT ?", (status, limit))
        return [dict(r) for r in rows]
