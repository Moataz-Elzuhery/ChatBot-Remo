# قناة الواتساب: واتساب بيبعت الرسايل هنا، والبوت بيرد عن طريق API
import hashlib
import hmac
import threading
from collections import deque

from flask import Blueprint, request

from chatbot.config import MAX_MESSAGE_LENGTH, WA_APP_SECRET, WA_VERIFY_TOKEN
from chatbot.data.messages import WA_HANDOFF, WA_UNSUPPORTED
from chatbot.services.reply_engine import answer
from chatbot.services.whatsapp_client import send_text

BluePrint = Blueprint("whatsapp", __name__)

_seen = deque(maxlen=1000)


def signature_ok(raw_body: bytes, header: str) -> bool:

    if not WA_APP_SECRET:
        return True
    expected = "sha256=" + hmac.new(WA_APP_SECRET.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), (header or "").encode())


@BluePrint.route("/webhook", methods=["GET"])
def verify():
    """واتساب بيستدعيه مرة واحدة وقت ربط الـ webhook."""
    token = request.args.get("hub.verify_token", "")
    ok = (
        request.args.get("hub.mode") == "subscribe"
        and WA_VERIFY_TOKEN
        and hmac.compare_digest(token.encode(), WA_VERIFY_TOKEN.encode())
    )
    if ok:
        return request.args.get("hub.challenge", ""), 200
    return "forbidden", 403


@BluePrint.route("/webhook", methods=["POST"])
def receive():
    if not signature_ok(request.get_data(), request.headers.get("X-Hub-Signature-256")):
        return "bad signature", 403

    payload = request.get_json(silent=True) or {}

    threading.Thread(target=process_payload, args=(payload,), daemon=True).start()
    return "ok", 200


def process_payload(payload: dict):
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            for msg in change.get("value", {}).get("messages", []):
                handle_message(msg)


def handle_message(msg: dict):
    msg_id = msg.get("id")
    if msg_id in _seen:
        return
    _seen.append(msg_id)

    sender = msg.get("from", "")
    if not sender:
        return

    # photo and voice 
    if msg.get("type") != "text":
        send_text(sender, WA_UNSUPPORTED)
        return

    text = msg.get("text", {}).get("body", "")[:MAX_MESSAGE_LENGTH]
    reply, answered = answer(text, "wa:" + sender)

    if not answered:
        # attention 
        print(f"HANDOFF: العميل {sender} سأل: {text}")
        reply = WA_HANDOFF

    send_text(sender, reply)
