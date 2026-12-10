# قناة تطبيق الموبايل (Flutter): بتستخدم نفس محرك الشات الموحد (reply_engine)
# بتقبل نص أو رسالة صوتية (voice) أو صورة (image)، والرد دايماً بيرجع نص (Text).
import base64
import hmac
import mimetypes
import os

from flask import Blueprint, jsonify, request

from chatbot.config import MAX_MESSAGE_LENGTH
from chatbot.routes import get_client_ip
from chatbot.services import conversation, media_understanding, reply_engine, store, supabase_client
from chatbot.services.speech import to_speech

bp = Blueprint("flutter", __name__, url_prefix="/api/flutter")


def _api_key_ok() -> bool:
    api_key = os.getenv("APP_API_KEY", "").strip()
    if not api_key:
        return True
    provided = request.headers.get("X-API-Key", "").strip()
    return bool(provided) and hmac.compare_digest(provided.encode(), api_key.encode())


@bp.before_request
def guard():
    if request.method == "OPTIONS":
        return None
    if not _api_key_ok():
        return jsonify({"error": "unauthorized"}), 401
    return None


def _normalize_user(raw_id: str, client_ip: str = "") -> str:
    uid = str(raw_id or "").strip()[:64]
    if not uid:
        uid = client_ip or get_client_ip()
    return uid if uid.startswith("app:") else "app:" + uid


def _guess_mime(file_storage, default_mime: str = "") -> str:
    mime = (file_storage.mimetype or "").strip().lower()
    if mime and mime != "application/octet-stream":
        return mime
    guessed, _ = mimetypes.guess_type(file_storage.filename or "")
    return guessed or default_mime


def _extract_media(data: dict):
    """بتستخرج (نوع_الميديا, البايتس, mime_type) سواء من multipart file أو base64 JSON."""
    if "audio" in request.files:
        f = request.files["audio"]
        return "audio", f.read(media_understanding.MAX_MEDIA_BYTES + 1), _guess_mime(f, "audio/ogg")
    if "image" in request.files:
        f = request.files["image"]
        return "image", f.read(media_understanding.MAX_MEDIA_BYTES + 1), _guess_mime(f, "image/jpeg")

    for kind, key, default_mime in (("audio", "audio_base64", "audio/ogg"), ("image", "image_base64", "image/jpeg")):
        raw_b64 = str(data.get(key, "")).strip()
        if raw_b64:
            if "," in raw_b64 and raw_b64.startswith("data:"):
                raw_b64 = raw_b64.split(",", 1)[1]
            try:
                raw = base64.b64decode(raw_b64, validate=True)
            except Exception:
                return kind, b"", ""
            return kind, raw, str(data.get("mime_type", default_mime)).strip()
    return None, b"", ""


@bp.route("/chat", methods=["POST"])
def chat():
    """استقبال نص أو صوت أو صورة من Flutter والرد دائماً كنص وحفظ المحادثة في Postgres."""
    is_multipart = bool(request.files) or request.content_type and "multipart/form-data" in request.content_type
    data = request.form.to_dict() if is_multipart else (request.get_json(silent=True) or {})

    client_ip = get_client_ip()
    user_id = _normalize_user(data.get("user_id", ""), client_ip)
    session_id = str(data.get("session_id", "")).strip()[:64]
    message = str(data.get("message", "")).strip()[:MAX_MESSAGE_LENGTH]

    media_kind, raw_bytes, mime = _extract_media(data)
    extra = {}

    if media_kind == "audio":
        understood, status = media_understanding.transcribe_audio(raw_bytes, mime, user_id=user_id, client_ip=client_ip)
        if status != "ok":
            reply = media_understanding.error_message(status, is_audio=True)
            session = conversation.get(user_id, session_id=session_id)
            return jsonify({"reply": reply, "speech": to_speech(reply), "session_id": session.session_id, "source": f"audio:{status}"})
        message = understood
        extra["transcript"] = understood
    elif media_kind == "image":
        understood, status = media_understanding.understand_image(
            raw_bytes, mime, caption=message, user_id=user_id, client_ip=client_ip,
        )
        if status != "ok":
            reply = media_understanding.error_message(status, is_audio=False)
            session = conversation.get(user_id, session_id=session_id)
            return jsonify({"reply": reply, "speech": to_speech(reply), "session_id": session.session_id, "source": f"image:{status}"})
        message = understood
        extra["understood"] = understood

    result = reply_engine.answer_detailed(
        message,
        user_id=user_id,
        client_ip=client_ip,
        session_id=session_id,
    )
    payload = {
        "reply": result["reply"],
        "speech": to_speech(result["reply"]),
        "session_id": result["session_id"],
        "source": result["source"],
        "message_id": result["message_id"],
    }
    payload.update(extra)
    return jsonify(payload)


@bp.route("/feedback", methods=["POST"])
def feedback():
    """تقييم رد البوت من Flutter (+1 مفيد / -1 غير مفيد) للتعلّم وتحسين الردود."""
    data = request.get_json(silent=True) or {}
    msg_id = str(data.get("message_id", "")).strip()[:64]
    rating = data.get("rating")
    if not msg_id or rating not in (1, -1, "1", "-1"):
        return jsonify({"error": "message_id and rating (1 or -1) are required"}), 400
    comment = str(data.get("comment", ""))[:500]
    res = store.record_feedback(msg_id, int(rating), comment=comment)
    if res is None:
        return jsonify({"error": "message_id not found"}), 404
    supabase_client.update_message_feedback(msg_id, int(rating), comment=comment)
    return jsonify({"status": "ok", "auto_learned": res["auto_learned"]})


@bp.route("/history", methods=["GET"])
def history():
    """جلب تاريخ محادثات العميل من Supabase (أو الذاكرة المحلية لو Supabase مش متفعل)."""
    raw_uid = request.args.get("user_id", "").strip()
    if not raw_uid:
        return jsonify({"error": "user_id is required"}), 400
    session_id = request.args.get("session_id", "").strip()[:64]
    try:
        limit = max(1, min(int(request.args.get("limit", "30")), 100))
    except ValueError:
        limit = 30

    user_id = _normalize_user(raw_uid)
    messages = conversation.get_history(user_id, session_id=session_id, limit=limit)
    return jsonify({"user_id": raw_uid, "messages": messages})


@bp.route("/session/reset", methods=["POST"])
def reset_session():
    """بدء محادثة جديدة للعميل مع الاحتفاظ بالمحادثات القديمة في الـ History."""
    data = request.get_json(silent=True) or {}
    raw_uid = str(data.get("user_id", "")).strip()
    if not raw_uid:
        return jsonify({"error": "user_id is required"}), 400
    session = conversation.reset(_normalize_user(raw_uid))
    return jsonify({"status": "ok", "session_id": session.session_id})
