# فهم الرسائل الصوتية (Voice) والصور (Image) وتحويلها لنص واضح يدخل على محرك الردود الموحّد.
# النتيجة النهائية للعميل بتكون دائماً رد نصي (Text) بنفس دقة المنيو والـ RAG والذاكرة.
from chatbot.data.messages import (AUDIO_UNCLEAR, GLOBAL_RATE_LIMITED, IMAGE_UNCLEAR,
                                   MEDIA_TOO_LARGE, MEDIA_UNSUPPORTED, RATE_LIMITED,
                                   TECHNICAL_PROBLEM)
from chatbot.services import gemini_client, rate_limiter

MAX_MEDIA_BYTES = 5 * 1024 * 1024  # 5 ميجابايت

_MIME_MAP = {
    "audio/mp3": "audio/mpeg",
    "audio/x-wav": "audio/wav",
    "audio/m4a": "audio/mp4",
    "audio/x-m4a": "audio/mp4",
    "image/jpg": "image/jpeg",
}

ALLOWED_AUDIO = {"audio/ogg", "audio/mpeg", "audio/wav", "audio/mp4", "audio/aac", "audio/webm"}
ALLOWED_IMAGE = {"image/jpeg", "image/png", "image/webp"}

AUDIO_PROMPT = (
    "فرّغ الرسالة الصوتية دي لنص عربي مصري واضح ومباشر زي ما العميل قاله بالظبط، "
    "من غير أي مقدمات أو شرح أو علامات تنصيص. "
    "لو الصوت فاضي أو مش مفهوم تماماً اكتب بالظبط: [UNCLEAR]"
)

IMAGE_PROMPT = (
    "دي صورة بعتها عميل لخدمة عملاء شركة ريماس لاند (منتجات ألبان وجبن وزبادي وحلويات). "
    "اكتب سطر أو سطرين بالعربي يوضحوا إيه اللي في الصورة (اسم المنتج المكتوب أو الظاهر، أو السؤال/المشكلة) "
    "علشان نقدر نجاوب عليه من المنيو أو خدمة العملاء. "
    "لو فيه تعليق من العميل مع الصورة اربطهم ببعض في سؤال واحد واضح ومختصر. "
    "لو الصورة مش واضحة خالص ومالهاش معنى اكتب بالظبط: [UNCLEAR]"
)


def normalize_mime(mime_type: str) -> str:
    base = (mime_type or "").split(";")[0].strip().lower()
    return _MIME_MAP.get(base, base)


def _validate(data: bytes, mime_type: str, allowed: set, user_id: str, client_ip: str):
    if not data:
        return None, "unclear"
    if len(data) > MAX_MEDIA_BYTES:
        return None, "too_large"
    clean_mime = normalize_mime(mime_type)
    if clean_mime not in allowed:
        return None, "unsupported_type"
    if not gemini_client.is_enabled():
        return None, "no_api_key"
    limit = rate_limiter.check(user_id, client_ip)
    if limit != "ok":
        return None, limit
    return clean_mime, "ok"


def transcribe_audio(data: bytes, mime_type: str, user_id: str = "local", client_ip: str = ""):
    """بتحوّل الصوت لنص عربي. بترجع (النص أو None، الحالة)."""
    if normalize_mime(mime_type) == "video/webm":
        mime_type = "audio/webm"
    clean_mime, status = _validate(data, mime_type, ALLOWED_AUDIO, user_id, client_ip)
    if status != "ok":
        return None, status
    text, g_status = gemini_client.generate_multimodal(AUDIO_PROMPT, data, clean_mime)
    if g_status != "ok":
        return None, g_status
    if not text or "[UNCLEAR]" in text:
        return None, "unclear"
    return text.strip()[:500], "ok"


def error_message(status: str, is_audio: bool = True) -> str:
    """الرسالة النصية المناسبة للعميل لما فهم الصوت أو الصورة يفشل."""
    if status == "too_large":
        return MEDIA_TOO_LARGE
    if status == "unsupported_type":
        return MEDIA_UNSUPPORTED
    if status == "global_rate_limit":
        return GLOBAL_RATE_LIMITED
    if status == "rate_limit":
        return RATE_LIMITED
    if status == "unclear":
        return AUDIO_UNCLEAR if is_audio else IMAGE_UNCLEAR
    return TECHNICAL_PROBLEM


def understand_image(data: bytes, mime_type: str, caption: str = "", user_id: str = "local", client_ip: str = ""):
    """بتفهم الصورة (+ تعليق العميل إن وُجد) وترجع سؤال/وصف نصي واضح يدخل على reply_engine."""
    clean_mime, status = _validate(data, mime_type, ALLOWED_IMAGE, user_id, client_ip)
    if status != "ok":
        return None, status
    prompt = IMAGE_PROMPT
    if caption and caption.strip():
        prompt += f"\nتعليق العميل مع الصورة: {caption.strip()[:300]}"
    text, g_status = gemini_client.generate_multimodal(prompt, data, clean_mime)
    if g_status != "ok":
        return None, g_status
    if not text or "[UNCLEAR]" in text:
        return None, "unclear"
    return text.strip()[:500], "ok"


def error_message(status: str, is_audio: bool = True) -> str:
    """الرسالة النصية المناسبة للعميل لما فهم الصوت أو الصورة يفشل."""
    if status == "too_large":
        return MEDIA_TOO_LARGE
    if status == "unsupported_type":
        return MEDIA_UNSUPPORTED
    if status == "global_rate_limit":
        return GLOBAL_RATE_LIMITED
    if status == "rate_limit":
        return RATE_LIMITED
    if status == "unclear":
        return AUDIO_UNCLEAR if is_audio else IMAGE_UNCLEAR
    return TECHNICAL_PROBLEM
