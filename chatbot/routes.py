import hmac
import os

from flask import Blueprint, jsonify, render_template, request

from chatbot import config
from chatbot.config import MAX_MESSAGE_LENGTH
from chatbot.services.reply_engine import get_reply
from chatbot.services.speech import to_speech

bp = Blueprint("main", __name__)


def get_client_ip() -> str:
    """بنجيب IP العميل الحقيقي. منثقش في هيدرات البروكسي إلا لو TRUST_PROXY=true في .env."""
    if os.getenv("TRUST_PROXY", str(config.TRUST_PROXY)).lower() == "true":
        cf_ip = request.headers.get("CF-Connecting-IP", "").strip()
        if cf_ip:
            return cf_ip
        forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
        if forwarded:
            return forwarded
    return request.remote_addr or "local"


def _allowed_origins():
    raw = os.getenv("ALLOWED_ORIGINS")
    if raw is None:
        return config.ALLOWED_ORIGINS
    return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]


def _is_trusted_web_request(data) -> bool:
    """ويدجت الموقع مابيقدرش يشيل مفتاح سري، فبنسمحله لو channel=web وجاي من نفس السيرفر أو دومين مسموح."""
    if data.get("channel") != "web":
        return False
    origin = request.headers.get("Origin", "").strip().rstrip("/")
    referer = request.headers.get("Referer", "").strip()
    self_origin = request.host_url.rstrip("/")

    allowed = set(_allowed_origins())
    allowed.add(self_origin)

    if origin:
        return origin in allowed
    if referer:
        return any(referer == a or referer.startswith(a + "/") for a in allowed)
    return False


def _chat_authorized(data) -> bool:
    api_key = os.getenv("APP_API_KEY", "").strip()
    if not api_key:
        return True
    provided = request.headers.get("X-API-Key", "").strip()
    if provided and hmac.compare_digest(provided.encode(), api_key.encode()):
        return True
    return _is_trusted_web_request(data)


@bp.route("/")
def index():
    return render_template("index.html")


def who_is_asking(data, client_ip: str = ""):
    """بنحدد مين السائل علشان الجلسة وحد الاستخدام يتحسبوا لكل مستخدم لوحده."""
    user_id = str(data.get("user_id", "")).strip()[:64]
    if user_id:
        # الويدجت بيبعت channel="web"، وأي عميل تاني بيبعت user_id بنعتبره "app"
        return ("web:" if data.get("channel") == "web" else "app:") + user_id
    return client_ip or get_client_ip()


@bp.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    if not _chat_authorized(data):
        return jsonify({"error": "unauthorized"}), 401
    client_ip = get_client_ip()
    message = str(data.get("message", ""))[:MAX_MESSAGE_LENGTH]
    reply = get_reply(message, who_is_asking(data, client_ip), client_ip=client_ip)
    # reply = النص المكتوب. speech = نسخة مناسبة للقراءة بصوت عالي (لو العميل بيستخدم TTS)
    return jsonify({"reply": reply, "speech": to_speech(reply)})


@bp.route("/health")
def health():
    """للمراقبة: بيقول إن السيرفر شغال."""
    return jsonify({"status": "ok"})
