# داشبورد بسيط: بيقرا ملف الإكسل بتاع الأسئلة غير المجابة ويعرضها في صفحة /dashboard
import hmac
import os
from collections import Counter
from datetime import date, datetime, timedelta

from flask import Blueprint, Response, render_template, request
from openpyxl import load_workbook

from chatbot.services.question_logger import LOG_FILE
from chatbot.services.text_utils import normalize

bp = Blueprint("dashboard", __name__)

# كل سبب: اسمه بالعربي + إيه اللي المفروض نعمله
REASONS = {
    "unsure": ("Gemini مش متأكد", "السؤال برا معلومات الشركة، ضيفه في intents.py"),
    "error": ("خطأ في Gemini", "راجع المفتاح واسم الموديل"),
    "rate_limit": ("وصل للحد الساعي", "زوّد GEMINI_LIMIT_PER_HOUR أو ضيف كلمات مفتاحية"),
    "no_api_key": ("مفيش مفتاح Gemini", "ضيف GEMINI_API_KEY في ملف .env"),
}
CHANNELS = {"web": "الموقع", "app": "التطبيق", "whatsapp": "واتساب"}


def check_password():
    """لو الباسورد صح بترجع None، لو غلط بترجع الرد اللي هيتبعت للمتصفح."""
    password = os.getenv("DASHBOARD_PASSWORD", "")
    if not password:
        return "الداشبورد مقفول. ضيف DASHBOARD_PASSWORD في ملف .env", 403

    auth = request.authorization  # اليوزر والباسورد اللي المتصفح بيسأل عليهم
    typed = auth.password if auth and auth.password else ""
    if not hmac.compare_digest(typed.encode(), password.encode()):
        return Response("محتاج باسورد", 401, {"WWW-Authenticate": 'Basic realm="RemasLand"'})
    return None


def hide_number(who):
    """بنخفي نص رقم العميل علشان الخصوصية: 201012345678 -> 2010****678"""
    if who.isdigit() and len(who) > 8:
        return who[:4] + "****" + who[-3:]
    return who


def read_questions():
    """بيقرا كل الأسئلة من الإكسل ويرجعها list، وكل سؤال dict."""
    if not LOG_FILE.exists():
        return []

    questions = []
    sheet = load_workbook(LOG_FILE, read_only=True).active
    for excel_row in sheet.iter_rows(min_row=2, values_only=True):
        day, time_, channel, who, text, reason = excel_row[:6]
        if not text:
            continue
        if isinstance(day, datetime):
            day = day.date()
        if not isinstance(day, date):
            continue
        questions.append({
            "date": day,
            "time": time_.strftime("%H:%M") if hasattr(time_, "strftime") else str(time_ or ""),
            "channel": channel or "web",
            "customer": hide_number(str(who or "")),
            "text": str(text),
            "reason": reason or "",
            "reason_name": REASONS.get(reason, (reason or "", ""))[0],  # السبب بالعربي
        })
    return questions


@bp.route("/dashboard")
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
