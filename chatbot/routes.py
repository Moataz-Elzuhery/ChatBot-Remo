from flask import Blueprint, jsonify, render_template, request

from chatbot.config import MAX_MESSAGE_LENGTH
from chatbot.services.reply_engine import get_reply
from chatbot.services.speech import to_speech

bp = Blueprint("main", __name__)


@bp.route("/")
def index():
    return render_template("index.html")


def who_is_asking(data):
    """بنحدد مين السائل علشان حد الاستخدام (rate limit) يتحسب لكل مستخدم لوحده.
    1) التطبيق بيبعت user_id ثابت لكل جهاز
    2) لو مفيش (زي ويدجت الموقع) بناخد IP الزائر الحقيقي
       (ورا سيرفر زي Render الـ IP بيجي في X-Forwarded-For، ومن غيره كل الناس كانت هتبان من IP واحد)
    """
    user_id = str(data.get("user_id", "")).strip()[:64]
    if user_id:
        # الويدجت بيبعت channel="web"، وأي حد تاني بيبعت user_id (تطبيق فلاتر) بنعتبره "app"
        return ("web:" if data.get("channel") == "web" else "app:") + user_id
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    return forwarded or request.remote_addr or "local"


@bp.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", ""))[:MAX_MESSAGE_LENGTH]
    reply = get_reply(message, who_is_asking(data))
    # reply = النص المكتوب. speech = نسخة مناسبة للقراءة بصوت عالي (التطبيق بيستخدمها في الـ TTS)
    return jsonify({"reply": reply, "speech": to_speech(reply)})


@bp.route("/health")
def health():
    """للمراقبة: بيقول إن السيرفر شغال. مطور فلاتر والـ IT يقدروا يفتحوه للتأكد."""
    return jsonify({"status": "ok"})
