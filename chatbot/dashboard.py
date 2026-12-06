# داشبورد بسيط: بيقرا ملف الإكسل بتاع الأسئلة غير المجابة ويعرضها في صفحة /dashboard
import hmac
import os
import threading
import time
from collections import Counter, defaultdict, deque
from datetime import date, datetime, timedelta

from flask import Blueprint, Response, render_template, request

from chatbot import config
from chatbot.routes import get_client_ip
from chatbot.services import store
from chatbot.services.text_utils import normalize

bp = Blueprint("dashboard", __name__)

_auth_lock = threading.Lock()
_failed_logins = defaultdict(deque)
_locked_until = {}

# كل سبب: اسمه بالعربي + إيه اللي المفروض نعمله
REASONS = {
    "unsure": ("Gemini مش متأكد", "السؤال برا معلومات الشركة، ضيفه في intents.py"),
    "error": ("خطأ في Gemini", "راجع المفتاح واسم الموديل"),
    "rate_limit": ("وصل للحد الساعي", "زوّد GEMINI_LIMIT_PER_HOUR أو ضيف كلمات مفتاحية"),
    "no_api_key": ("مفيش مفتاح Gemini", "ضيف GEMINI_API_KEY في ملف .env"),
}
CHANNELS = {"web": "الموقع", "app": "التطبيق", "whatsapp": "واتساب"}


def reset_auth_limits():
    """لتصفير قفل محاولات الدخول في الاختبارات."""
    with _auth_lock:
        _failed_logins.clear()
        _locked_until.clear()


def check_password():
    """لو الباسورد صح بترجع None، لو غلط بترجع الرد اللي هيتبعت للمتصفح."""
    password = os.getenv("DASHBOARD_PASSWORD", "")
    if not password:
        # 404 بدل 403 علشان مانكشفش إن فيه لوحة تحكم أصلاً
        return "", 404

    ip = get_client_ip()
    now = time.time()
    max_attempts = config.DASHBOARD_MAX_ATTEMPTS
    lockout = config.DASHBOARD_LOCKOUT_SECONDS

    with _auth_lock:
        if now < _locked_until.get(ip, 0):
            return Response("محاولات دخول كثيرة، برجاء المحاولة لاحقاً", 429)

    auth = request.authorization  # اليوزر والباسورد اللي المتصفح بيسأل عليهم
    if auth is None:
        return Response("محتاج باسورد", 401, {"WWW-Authenticate": 'Basic realm="RemasLand"'})

    typed = auth.password or ""
    if not hmac.compare_digest(typed.encode(), password.encode()):
        with _auth_lock:
            q = _failed_logins[ip]
            while q and now - q[0] > lockout:
                q.popleft()
            q.append(now)
            if len(q) >= max_attempts:
                _locked_until[ip] = now + lockout
                q.clear()
                print(f"[dashboard] قفل مؤقت للـ IP {ip} بعد {max_attempts} محاولات دخول غلط")
        return Response("محتاج باسورد", 401, {"WWW-Authenticate": 'Basic realm="RemasLand"'})

    with _auth_lock:
        _failed_logins.pop(ip, None)
        _locked_until.pop(ip, None)
    return None


def hide_number(who):
    """بنخفي نص رقم العميل علشان الخصوصية: 201012345678 -> 2010****678"""
    if who.isdigit() and len(who) > 8:
        return who[:4] + "****" + who[-3:]
    return who


def read_questions():
    """بيقرا كل الأسئلة غير المجابة من قاعدة البيانات (SQLite) ويرجعها list من dict."""
    from contextlib import closing
    with closing(store.connect()) as db:
        rows = db.execute("SELECT ts, channel, user, text, reason FROM questions "
                          "WHERE reason != 'gemini_answer' ORDER BY id").fetchall()

    questions = []
    for row in rows:
        moment = datetime.fromisoformat(row["ts"])
        questions.append({
            "date": moment.date(),
            "time": moment.strftime("%H:%M"),
            "channel": row["channel"],
            "customer": hide_number(row["user"]),
            "text": row["text"],
            "reason": row["reason"],
            "reason_name": REASONS.get(row["reason"], (row["reason"], ""))[0],   # السبب بالعربي
        })
    return questions


@bp.route("", strict_slashes=False)
def dashboard():
    denied = check_password()
    if denied:
        return denied

    # الفلتر: الكل / الموقع / واتساب (بييجي من الرابط ?channel=whatsapp)
    selected_channel = request.args.get("channel", "")
    all_questions = read_questions()
    if selected_channel:
        questions = [q for q in all_questions if q["channel"] == selected_channel]
    else:
        questions = all_questions

    # عدد الأسئلة في كل يوم من آخر 14 يوم (الرسم بيتعمل في dashboard.js)
    today = date.today()
    count_per_day = Counter(q["date"] for q in questions)
    daily_counts = []
    for days_ago in range(13, -1, -1):
        day = today - timedelta(days=days_ago)
        daily_counts.append({
            "label": day.strftime("%d/%m"),
            "count": count_per_day.get(day, 0),
            "is_today": day == today,
        })

    # الأسئلة المتكررة (بنوحد الكتابة الأول علشان "أسعار" و"اسعار" يتحسبوا واحد)
    groups = {}
    for q in questions:
        key = normalize(q["text"])
        if key not in groups:
            groups[key] = {"text": q["text"], "count": 0}
        groups[key]["count"] += 1
    top_questions = sorted(groups.values(), key=lambda g: g["count"], reverse=True)[:10]

    # أسباب الفشل
    failure_reasons = []
    for code, how_many in Counter(q["reason"] for q in questions).most_common():
        name, hint = REASONS.get(code, (code, ""))
        failure_reasons.append({"name": name, "hint": hint, "count": how_many})

    # آخر 30 سؤال
    latest_questions = sorted(questions, key=lambda q: (q["date"], q["time"]), reverse=True)[:30]

    return render_template(
        "dashboard.html",
        selected_channel=selected_channel,
        channel_names=CHANNELS,
        channel_counts={key: sum(1 for q in all_questions if q["channel"] == key) for key in CHANNELS},
        all_questions_count=len(all_questions),
        total_questions=len(questions),
        today_count=count_per_day.get(today, 0),
        week_count=sum(day["count"] for day in daily_counts[-7:]),
        repeated_count=sum(1 for g in groups.values() if g["count"] > 1),
        daily_counts=daily_counts,
        top_questions=top_questions,
        failure_reasons=failure_reasons,
        latest_questions=latest_questions,
    )
