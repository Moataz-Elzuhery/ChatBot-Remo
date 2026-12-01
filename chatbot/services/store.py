# قاعدة بيانات SQLite:
#  - الأسئلة اللي البوت معرفش يرد عليها (questions) وتجميع المتشابه منها (clusters)
#  - المسودات المقترحة (drafts)
#  - قاعدة المعرفة: الإجابات اللي المسؤول اعتمدها (kb_entries)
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
CREATE TABLE IF NOT EXISTS drafts (
    cluster_id INTEGER PRIMARY KEY REFERENCES clusters(id),
    answer TEXT NOT NULL,
    source TEXT NOT NULL,                   -- gemini / manual
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS kb_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question TEXT NOT NULL,                 -- السؤال الأساسي
    variants TEXT NOT NULL DEFAULT '',      -- صيغ تانية للسؤال (سطر لكل صيغة)
    answer TEXT NOT NULL,                   -- الإجابة المعتمدة
    cluster_id INTEGER,                     -- المجموعة اللي اتعملت منها (لو فيه)
    active INTEGER NOT NULL DEFAULT 1,      -- 0 = معطلة، البوت مش هيستخدمها
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def connect():
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_FILE, timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    # أعمدة اتضافت بعد النسخة الأولى: بنضيفها لو القاعدة قديمة
    _add_column(db, "clusters", "kind", "TEXT NOT NULL DEFAULT 'unanswered'")   # unanswered / gemini
    _add_column(db, "clusters", "sample_answer", "TEXT NOT NULL DEFAULT ''")    # آخر رد Gemini على المجموعة
    _add_column(db, "kb_entries", "hits", "INTEGER NOT NULL DEFAULT 0")         # كام مرة اتستخدمت
    db.commit()
    return db


def _add_column(db, table, column, ddl):
    if column not in [r["name"] for r in db.execute(f"PRAGMA table_info({table})")]:
        db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def _now():
    return datetime.now().isoformat(timespec="seconds")


def _now_precise():
    """بالميكروثانية: علشان أي تعديل في قاعدة المعرفة يغيّر نسخة الفهرس حتى لو في نفس الثانية."""
    return datetime.now().isoformat(timespec="microseconds")


def _query(sql, params=()):
    with closing(connect()) as db:
        return [dict(r) for r in db.execute(sql, params)]


def _write(sql, params=()):
    """بينفذ أمر كتابة واحد وبيرجع رقم الصف الجديد."""
    with _lock, closing(connect()) as db:
        cursor = db.execute(sql, params)
        db.commit()
        return cursor.lastrowid


# ------------------------------------------------------------------
# 1) تسجيل الأسئلة وتجميعها
# ------------------------------------------------------------------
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


def _record(text, reason, user_id, kind, answer=""):
    """بيحط السؤال في أقرب مجموعة من نفس النوع (أو يعمل مجموعة جديدة). بيرجع رقم المجموعة."""
    channel, who = split_user(user_id)
    tokens = tokenize(text) or [text.strip()]
    now = _now()

    with _lock, closing(connect()) as db:
        best_id, best_score = None, 0.0
        for row in db.execute("SELECT id, tokens FROM clusters WHERE kind = ?", (kind,)):
            score = similarity(tokens, json.loads(row["tokens"]))
            if score > best_score:
                best_id, best_score = row["id"], score

        if best_id is not None and best_score >= SIMILARITY_LIMIT:
            # لو المجموعة كانت اتجاوبت وفضل السؤال بيتكرر، بنفتحها تاني للمراجعة.
            # والمتجاهلة بتفضل متجاهلة (بس بنعد المرات).
            db.execute("UPDATE clusters SET count = count + 1, last_seen = ?, "
                       "sample_answer = CASE WHEN ? != '' THEN ? ELSE sample_answer END, "
                       "status = CASE WHEN status = 'answered' THEN 'open' ELSE status END WHERE id = ?",
                       (now, answer, answer, best_id))
            cluster_id = best_id
        else:
            cursor = db.execute(
                "INSERT INTO clusters (label, tokens, first_seen, last_seen, kind, sample_answer) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (text.strip(), json.dumps(tokens, ensure_ascii=False), now, now, kind, answer),
            )
            cluster_id = cursor.lastrowid

        db.execute(
            "INSERT INTO questions (cluster_id, ts, channel, user, text, reason) VALUES (?, ?, ?, ?, ?, ?)",
            (cluster_id, now, channel, who, text.strip(), reason),
        )
        db.commit()
        return cluster_id


def record_question(text, reason, user_id="local"):
    """سؤال البوت معرفش يرد عليه."""
    if not LOG_UNANSWERED:
        return None
    return _record(text, reason, user_id, "unanswered")


def record_gemini_answer(text, answer, user_id="local"):
    """سؤال Gemini جاوب عليه. بيتسجل للمراجعة بس: مبيبقاش معرفة إلا لو المسؤول اعتمده."""
    if not LOG_UNANSWERED or len(tokenize(text)) < 2:     # "اه" و"تمام" مش مهمين
        return None
    return _record(text, "gemini_answer", user_id, "gemini", answer)


# ------------------------------------------------------------------
# 2) قراءة المجموعات (للمراجعة)
# ------------------------------------------------------------------
def list_clusters(status="open", kind="unanswered", limit=200):
    return _query("SELECT id, label, count, status, kind, sample_answer, last_seen FROM clusters "
                  "WHERE status = ? AND kind = ? ORDER BY count DESC, last_seen DESC LIMIT ?",
                  (status, kind, limit))


top_clusters = lambda limit=20, status="open": list_clusters(status, "unanswered", limit)   # الاسم القديم


def status_counts(kind="unanswered"):
    return {r["status"]: r["n"] for r in _query(
        "SELECT status, COUNT(*) AS n FROM clusters WHERE kind = ? GROUP BY status", (kind,))}


def get_cluster(cluster_id):
    rows = _query("SELECT id, label, count, status, kind, sample_answer, first_seen, last_seen "
                  "FROM clusters WHERE id = ?", (cluster_id,))
    return rows[0] if rows else None


def cluster_examples(cluster_id, limit=10):
    return _query("SELECT ts, channel, text FROM questions WHERE cluster_id = ? ORDER BY id DESC LIMIT ?",
                  (cluster_id, limit))


def set_cluster_status(cluster_id, status):
    _write("UPDATE clusters SET status = ? WHERE id = ?", (status, cluster_id))


# ------------------------------------------------------------------
# 3) المسودات
# ------------------------------------------------------------------
def get_draft(cluster_id):
    rows = _query("SELECT answer, source, updated_at FROM drafts WHERE cluster_id = ?", (cluster_id,))
    return rows[0] if rows else None


def save_draft(cluster_id, answer, source):
    _write("INSERT OR REPLACE INTO drafts (cluster_id, answer, source, updated_at) VALUES (?, ?, ?, ?)",
           (cluster_id, answer, source, _now()))


# ------------------------------------------------------------------
# 4) قاعدة المعرفة (الإجابات المعتمدة بس)
# ------------------------------------------------------------------
def list_kb():
    return _query("SELECT id, question, variants, answer, cluster_id, active, hits, updated_at FROM kb_entries "
                  "ORDER BY active DESC, updated_at DESC")


def add_kb(question, variants, answer, cluster_id=None):
    now = _now_precise()
    return _write("INSERT INTO kb_entries (question, variants, answer, cluster_id, created_at, updated_at) "
                  "VALUES (?, ?, ?, ?, ?, ?)", (question, variants, answer, cluster_id, now, now))


def update_kb(kb_id, question, variants, answer):
    _write("UPDATE kb_entries SET question = ?, variants = ?, answer = ?, updated_at = ? WHERE id = ?",
           (question, variants, answer, _now_precise(), kb_id))


def set_kb_active(kb_id, active):
    _write("UPDATE kb_entries SET active = ?, updated_at = ? WHERE id = ?", (1 if active else 0, _now_precise(), kb_id))


def kb_hit(kb_id):
    """بنعد كام مرة البوت رد بالإجابة دي (من غير ما نغير تاريخ التعديل)."""
    _write("UPDATE kb_entries SET hits = hits + 1 WHERE id = ?", (kb_id,))


def kb_version():
    """بتتغير لما أي إجابة تتضاف أو تتعدل أو تتعطل: علشان البحث يعرف يحدّث نفسه."""
    row = _query("SELECT COUNT(*) AS n, COALESCE(MAX(updated_at), '') AS m, COALESCE(SUM(active), 0) AS a "
                 "FROM kb_entries")[0]
    return (row["n"], row["m"], row["a"])


def delete_kb(kb_id):
    _write("DELETE FROM kb_entries WHERE id = ?", (kb_id,))


def approve_cluster(cluster_id, question, variants, answer):
    """اعتماد: بيضيف الإجابة لقاعدة المعرفة ويقفل المجموعة. بيرجع رقم الإجابة."""
    kb_id = add_kb(question, variants, answer, cluster_id)
    set_cluster_status(cluster_id, "answered")
    _write("DELETE FROM drafts WHERE cluster_id = ?", (cluster_id,))
    return kb_id
