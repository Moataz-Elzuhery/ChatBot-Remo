# ذاكرة المحادثة: كل عميل (user_id) ليه جلسة مستقلة.
# الجلسة بتتنسي بعد 30 دقيقة من آخر رسالة، وبتتمسح لو السيرفر اتعمله restart.
import threading
import time
from collections import deque

SESSION_TTL = 30 * 60   # ثواني
MAX_TURNS = 10          # عدد الرسايل (عميل + بوت) اللي بنفتكرها


class Session:
    def __init__(self):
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


def get(user_id):
    """بترجع جلسة العميل (أو بتعمل واحدة جديدة لو قديمة أو مش موجودة)."""
    now = time.time()
    with _lock:
        if len(_sessions) > 500:   # تنظيف الجلسات المنتهية
            for key in [k for k, s in _sessions.items() if now - s.updated > SESSION_TTL]:
                del _sessions[key]
        session = _sessions.get(user_id)
        if session is None or now - session.updated > SESSION_TTL:
            session = _sessions[user_id] = Session()
        session.updated = now
        return session
