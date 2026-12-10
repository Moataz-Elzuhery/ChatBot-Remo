# كشف ردود فعل العملاء التلقائية من كلامهم في المحادثة (بدون أزرار، شغال على كل القنوات ومنها واتساب).
from chatbot.services.text_utils import normalize

_POSITIVE_PHRASES = (
    "شكرا", "شكراً", "تسلم", "متشكر", "ممتاز", "تمام", "كويس جدا",
    "واضح", "فهمت", "جزاك الله", "الف شكر", "ميرسي", "مظبوط", "ايوه كده",
)

_NEGATIVE_PHRASES = (
    "مش فاهم", "مفهمتش", "مش واضح", "مش ده قصدي", "مش قصدي", "غلط",
    "الاجابه غلط", "مش صح", "مجاوبتش", "انت مش فاهمني", "رد مش مفيد",
)


def detect_reaction(message: str) -> int:
    """بيرجع +1 لو رد فعل إيجابي، -1 لو سلبي، أو 0 لو سؤال/كلام عادي."""
    norm = normalize(message)
    if not norm:
        return 0
    words = norm.split()
    if len(words) > 6:
        return 0

    if any(p in norm for p in _NEGATIVE_PHRASES):
        return -1
    if any(p in norm for p in _POSITIVE_PHRASES):
        return 1
    return 0
