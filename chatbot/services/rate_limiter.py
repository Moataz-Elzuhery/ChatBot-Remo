import threading
import time
from collections import defaultdict, deque

from chatbot import config

HOUR = 3600
DAY = 86400

_lock = threading.Lock()
_user_calls = defaultdict(deque)
_ip_calls = defaultdict(deque)
_global_hour = deque()
_global_day = deque()
_last_global_warn = 0.0


def _prune(q: deque, cutoff: float):
    while q and q[0] <= cutoff:
        q.popleft()


def _cleanup_map(store_map: dict, cutoff: float):
    if len(store_map) <= 500:
        return
    stale = [k for k, q in store_map.items() if not q or q[-1] <= cutoff]
    for k in stale:
        del store_map[k]


def check(user_id: str, client_ip: str = "") -> str:
    """بيفحص حدود استخدام Gemini وبيرجع: 'ok' أو 'rate_limit' أو 'global_rate_limit'."""
    global _last_global_warn
    now = time.time()
    hour_ago = now - HOUR
    day_ago = now - DAY

    with _lock:
        _prune(_global_hour, hour_ago)
        _prune(_global_day, day_ago)

        if (
            (config.GEMINI_GLOBAL_LIMIT_PER_HOUR > 0 and len(_global_hour) >= config.GEMINI_GLOBAL_LIMIT_PER_HOUR)
            or (config.GEMINI_GLOBAL_LIMIT_PER_DAY > 0 and len(_global_day) >= config.GEMINI_GLOBAL_LIMIT_PER_DAY)
        ):
            if now - _last_global_warn >= 60:
                print(
                    f"[rate_limit] وصل السيرفر للحد الكلي لـ Gemini "
                    f"(ساعة: {len(_global_hour)}/{config.GEMINI_GLOBAL_LIMIT_PER_HOUR}, "
                    f"يوم: {len(_global_day)}/{config.GEMINI_GLOBAL_LIMIT_PER_DAY})"
                )
                _last_global_warn = now
            return "global_rate_limit"

        _cleanup_map(_user_calls, hour_ago)
        uq = _user_calls[user_id]
        _prune(uq, hour_ago)
        if config.GEMINI_LIMIT_PER_HOUR > 0 and len(uq) >= config.GEMINI_LIMIT_PER_HOUR:
            return "rate_limit"

        iq = None
        if client_ip:
            _cleanup_map(_ip_calls, hour_ago)
            iq = _ip_calls[client_ip]
            _prune(iq, hour_ago)
            if config.GEMINI_LIMIT_PER_IP_HOUR > 0 and len(iq) >= config.GEMINI_LIMIT_PER_IP_HOUR:
                return "rate_limit"

        uq.append(now)
        if iq is not None:
            iq.append(now)
        _global_hour.append(now)
        _global_day.append(now)
        return "ok"


def allow(user_id: str, client_ip: str = "") -> bool:
    """للتوافق مع الكود القديم: بيرجع True لو مسموح."""
    return check(user_id, client_ip) == "ok"


def reset():
    """لتصفير العدّادات في الاختبارات."""
    global _last_global_warn
    with _lock:
        _user_calls.clear()
        _ip_calls.clear()
        _global_hour.clear()
        _global_day.clear()
        _last_global_warn = 0.0
