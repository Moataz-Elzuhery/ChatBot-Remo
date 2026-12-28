# عميل خفيف لـ Supabase عبر REST API (PostgREST) باستخدام requests فقط.
# لو SUPABASE_URL أو SUPABASE_SERVICE_ROLE_KEY فاضيين، البوت بيكمل تلقائياً بالمنيو المحلي والذاكرة المحلية.
import os
from datetime import datetime, timezone

import requests

from chatbot import config


def _url() -> str:
    return os.getenv("SUPABASE_URL", config.SUPABASE_URL).strip().rstrip("/")


def _key() -> str:
    return os.getenv("SUPABASE_SERVICE_ROLE_KEY", config.SUPABASE_KEY).strip()


def is_enabled() -> bool:
    return bool(_url() and _key())


def _headers(prefer: str = "") -> dict:
    key = _key()
    headers = {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    if prefer:
        headers["Prefer"] = prefer
    return headers


def _endpoint(table: str) -> str:
    return f"{_url()}/rest/v1/{table}"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ------------------------------------------------------------------
# 1) المنيو (menu_items)
# ------------------------------------------------------------------
def fetch_menu_items():
    """بيرجع كل أصناف المنيو من Supabase (على دفعات 1000)، أو None لو مش متفعل أو حصل خطأ."""
    if not is_enabled():
        return None
    rows, offset, page_size = [], 0, 1000
    try:
        while True:
            res = requests.get(
                _endpoint("menu_items"),
                headers=_headers(),
                params={
                    "select": "sku,group_name,section,unit,name,details,price,old_price,available",
                    "order": "id.asc",
                    "limit": page_size,
                    "offset": offset,
                },
                timeout=config.SUPABASE_TIMEOUT,
            )
            if not res.ok:
                print("[supabase] فشل جلب المنيو:", res.status_code, res.text[:200])
                return None
            batch = res.json()
            rows.extend(batch)
            if len(batch) < page_size:
                return rows
            offset += page_size
    except Exception as e:
        print("[supabase] خطأ في جلب المنيو:", e)
        return None


def upsert_menu_items(rows: list) -> bool:
    """بيرفع أو يحدّث أصناف المنيو في Supabase (على دفعات)."""
    if not is_enabled() or not rows:
        return False
    try:
        for i in range(0, len(rows), 100):
            batch = rows[i:i + 100]
            res = requests.post(
                _endpoint("menu_items"),
                headers=_headers("resolution=merge-duplicates,return=minimal"),
                params={"on_conflict": "name,price"},
                json=batch,
                timeout=max(config.SUPABASE_TIMEOUT, 15),
            )
            if not res.ok:
                print("[supabase] فشل رفع المنيو:", res.status_code, res.text[:250])
                return False
        return True
    except Exception as e:
        print("[supabase] خطأ في رفع المنيو:", e)
        return False


# ------------------------------------------------------------------
# 2) جلسات العملاء (chat_sessions)
# ------------------------------------------------------------------
def get_active_session(user_id: str, session_id: str = ""):
    """بيجيب الجلسة النشطة للعميل (أو جلسة محددة بـ session_id)."""
    if not is_enabled():
        return None
    params = {"select": "session_id,user_id,channel,last_items,unclear_count,updated_at", "limit": 1}
    if session_id:
        params["session_id"] = f"eq.{session_id}"
        params["user_id"] = f"eq.{user_id}"
    else:
        params["user_id"] = f"eq.{user_id}"
        params["is_active"] = "eq.true"
        params["order"] = "updated_at.desc"
    try:
        res = requests.get(_endpoint("chat_sessions"), headers=_headers(), params=params, timeout=config.SUPABASE_TIMEOUT)
        if not res.ok:
            return None
        data = res.json()
        return data[0] if data else None
    except Exception as e:
        print("[supabase] خطأ في قراءة الجلسة:", e)
        return None


def upsert_session(session_id: str, user_id: str, channel: str, last_items: list, unclear_count: int, is_active: bool = True) -> bool:
    if not is_enabled():
        return False
    payload = {
        "session_id": session_id,
        "user_id": user_id,
        "channel": channel,
        "last_items": last_items,
        "unclear_count": int(unclear_count),
        "is_active": bool(is_active),
        "updated_at": _now_iso(),
    }
    try:
        res = requests.post(
            _endpoint("chat_sessions"),
            headers=_headers("resolution=merge-duplicates,return=minimal"),
            params={"on_conflict": "session_id"},
            json=payload,
            timeout=config.SUPABASE_TIMEOUT,
        )
        if not res.ok:
            print("[supabase] فشل حفظ الجلسة:", res.status_code, res.text[:200])
            return False
        return True
    except Exception as e:
        print("[supabase] خطأ في حفظ الجلسة:", e)
        return False


def deactivate_user_sessions(user_id: str) -> bool:
    """بيقفل الجلسات النشطة للعميل عند بدء محادثة جديدة (مع الاحتفاظ بالتاريخ)."""
    if not is_enabled():
        return False
    try:
        res = requests.patch(
            _endpoint("chat_sessions"),
            headers=_headers("return=minimal"),
            params={"user_id": f"eq.{user_id}", "is_active": "eq.true"},
            json={"is_active": False, "updated_at": _now_iso()},
            timeout=config.SUPABASE_TIMEOUT,
        )
        return res.ok
    except Exception as e:
        print("[supabase] خطأ في إغلاق الجلسة:", e)
        return False


# ------------------------------------------------------------------
# 3) سجل المحادثات (chat_messages — Postgres Chat Memory & History)
# ------------------------------------------------------------------
def insert_message(session_id: str, user_id: str, channel: str, role: str, message: str, source: str = "", message_id: str = "") -> bool:
    if not is_enabled() or not message:
        return False
    payload = {
        "session_id": session_id,
        "user_id": user_id,
        "channel": channel,
        "role": role,
        "message": message[:4000],
        "source": source[:64],
    }
    if message_id:
        payload["message_id"] = message_id[:64]
    try:
        res = requests.post(
            _endpoint("chat_messages"),
            headers=_headers("return=minimal"),
            json=payload,
            timeout=config.SUPABASE_TIMEOUT,
        )
        if not res.ok:
            if res.status_code == 400 and "message_id" in res.text and "message_id" in payload:
                print("[supabase] عمود message_id غير موجود — يرجى تنفيذ supabase_schema.sql في SQL Editor. سيتم الحفظ بدونه مؤقتاً.")
                payload.pop("message_id", None)
                res = requests.post(
                    _endpoint("chat_messages"),
                    headers=_headers("return=minimal"),
                    json=payload,
                    timeout=config.SUPABASE_TIMEOUT,
                )
            if not res.ok:
                print("[supabase] فشل حفظ الرسالة:", res.status_code, res.text[:200])
                return False
        return True
    except Exception as e:
        print("[supabase] خطأ في حفظ الرسالة:", e)
        return False


def update_message_feedback(message_id: str, rating: int, comment: str = "") -> bool:
    if not is_enabled() or not message_id:
        return False
    try:
        res = requests.patch(
            _endpoint("chat_messages"),
            headers=_headers("return=minimal"),
            params={"message_id": f"eq.{message_id}"},
            json={"rating": int(rating), "feedback_comment": (comment or "")[:500]},
            timeout=config.SUPABASE_TIMEOUT,
        )
        return res.ok
    except Exception as e:
        print("[supabase] خطأ في حفظ التقييم:", e)
        return False


def fetch_messages(user_id: str, session_id: str = "", limit: int = 30) -> list:
    """بيرجع آخر الرسائل مرتبة من الأقدم للأحدث (للذاكرة أو شاشة History في Flutter)."""
    if not is_enabled():
        return []
    limit = max(1, min(int(limit), 100))
    params = {
        "select": "id,session_id,role,message,source,created_at",
        "user_id": f"eq.{user_id}",
        "order": "id.desc",
        "limit": limit,
    }
    if session_id:
        params["session_id"] = f"eq.{session_id}"
    try:
        res = requests.get(_endpoint("chat_messages"), headers=_headers(), params=params, timeout=config.SUPABASE_TIMEOUT)
        if not res.ok:
            return []
        rows = res.json()
        rows.reverse()
        return rows
    except Exception as e:
        print("[supabase] خطأ في جلب المحادثات:", e)
        return []
