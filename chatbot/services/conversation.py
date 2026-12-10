import threading
import time
import uuid
from collections import deque
from types import SimpleNamespace

from chatbot.services import supabase_client

SESSION_TTL = 30 * 60   # ثواني (للذاكرة المحلية)
MAX_TURNS = 10          # عدد الرسايل (عميل + بوت) اللي بنفتكرها في السياق


def _channel_of(user_id: str) -> str:
    for prefix, channel in (("wa:", "whatsapp"), ("app:", "app"), ("web:", "web")):
        if user_id.startswith(prefix):
            return channel
    return "web"


class Session:
    def __init__(self, session_id: str = "", channel: str = "web"):
        self.session_id = session_id or uuid.uuid4().hex[:16]
        self.channel = channel
        self.turns = deque(maxlen=MAX_TURNS)   # (role, text)
        self.last_items = []                   # آخر أصناف اتكلمنا عنها (علشان "سعره كام؟")
        self.unclear = 0                       # كام مرة ورا بعض معرفناش نرد
        self.updated = time.time()

    @property
    def is_new(self):
        return not self.turns

    def add(self, role, text):
        self.turns.append((role, text))

    def history(self):
        """المحادثة بصيغة Gemini: user / assistant"""
        return [{"role": "user" if role == "user" else "assistant", "content": text}
                for role, text in self.turns]


_sessions = {}
_lock = threading.Lock()


def _hydrate_from_supabase(user_id: str, session_id: str = ""):
    """لو Supabase متفعل والجلسة مش في الـ RAM (بعد restart مثلاً)، بنرجّعها من Postgres."""
    if not supabase_client.is_enabled():
        return None
    row = supabase_client.get_active_session(user_id, session_id)
    if not row:
        return None
    sid = row["session_id"]
    session = Session(session_id=sid, channel=row.get("channel") or _channel_of(user_id))
    session.unclear = int(row.get("unclear_count") or 0)
    raw_items = row.get("last_items") or []
    session.last_items = [
        SimpleNamespace(name=it["name"] if isinstance(it, dict) else str(it))
        for it in raw_items[:3]
        if it
    ]
    for m in supabase_client.fetch_messages(user_id, session_id=sid, limit=MAX_TURNS):
        session.add(m["role"], m["message"])
    return session


def get(user_id: str, session_id: str = "") -> Session:
    """بترجع جلسة العميل (من الـ RAM أو Postgres أو تعمل واحدة جديدة)."""
    now = time.time()
    cache_key = (user_id, session_id) if session_id else (user_id, "")
    with _lock:
        if len(_sessions) > 500:   # تنظيف الجلسات المنتهية
            for key in [k for k, s in _sessions.items() if now - s.updated > SESSION_TTL]:
                del _sessions[key]
        session = _sessions.get(cache_key)
        if session is not None and now - session.updated <= SESSION_TTL:
            session.updated = now
            return session

    # خارج الـ lock علشان مانعطلش باقي الخيوط أثناء الاتصال بـ Supabase
    restored = _hydrate_from_supabase(user_id, session_id)
    session = restored or Session(session_id=session_id, channel=_channel_of(user_id))
    session.updated = time.time()
    with _lock:
        _sessions[cache_key] = session
    return session


def persist_turn(session: Session, user_id: str, user_text: str, bot_text: str, source: str = "", message_id: str = ""):
    """بتحفظ الرسالة والرد في الـ RAM + في Supabase Postgres لو متفعل."""
    session.add("user", user_text)
    session.add("bot", bot_text)
    session.updated = time.time()

    if not supabase_client.is_enabled():
        return
    item_names = [getattr(i, "name", str(i)) for i in session.last_items[:3]]
    supabase_client.upsert_session(
        session_id=session.session_id,
        user_id=user_id,
        channel=session.channel,
        last_items=item_names,
        unclear_count=session.unclear,
        is_active=True,
    )
    supabase_client.insert_message(session.session_id, user_id, session.channel, "user", user_text, source="user")
    supabase_client.insert_message(
        session.session_id, user_id, session.channel, "bot", bot_text, source=source, message_id=message_id,
    )


def reset(user_id: str) -> Session:
    """بتبدأ جلسة جديدة للعميل مع الاحتفاظ بالمحادثات القديمة في Postgres."""
    with _lock:
        for key in [k for k in list(_sessions) if k[0] == user_id]:
            del _sessions[key]
    if supabase_client.is_enabled():
        supabase_client.deactivate_user_sessions(user_id)
    session = Session(channel=_channel_of(user_id))
    if supabase_client.is_enabled():
        supabase_client.upsert_session(session.session_id, user_id, session.channel, [], 0, is_active=True)
    with _lock:
        _sessions[(user_id, "")] = session
    return session


def get_history(user_id: str, session_id: str = "", limit: int = 30) -> list:
    """بترجع سجل المحادثة من Postgres (أو من الـ RAM لو Supabase مش متفعل)."""
    if supabase_client.is_enabled():
        return supabase_client.fetch_messages(user_id, session_id=session_id, limit=limit)
    cache_key = (user_id, session_id) if session_id else (user_id, "")
    with _lock:
        session = _sessions.get(cache_key) or _sessions.get((user_id, ""))
        if not session:
            return []
        return [
            {"session_id": session.session_id, "role": role, "message": text, "source": "", "created_at": ""}
            for role, text in list(session.turns)[-limit:]
        ]


def clear_memory():
    """لتصفير كاش الجلسات في الاختبارات."""
    with _lock:
        _sessions.clear()
