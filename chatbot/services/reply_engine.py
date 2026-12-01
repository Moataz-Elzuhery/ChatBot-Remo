import os

from chatbot.data.messages import (CLARIFY, EMPTY_MESSAGE, FALLBACK, GREETING_AGAIN,
                                   RATE_LIMITED, TECHNICAL_PROBLEM)
from chatbot.services import (conversation, gemini_client, keyword_matcher, menu_search,
                              rate_limiter, store)
from chatbot.services.question_logger import log_unanswered
from chatbot.services.text_utils import normalize

# للمراجعة: شغّل CHAT_DEBUG=1 وهتشوف في التيرمينال مين رد على كل رسالة (المنيو / نية جاهزة / Gemini ...)
DEBUG = os.getenv("CHAT_DEBUG") == "1"


def _trace(path, user_id, message):
    if DEBUG:
        print(f"[chat] {path:<24} | {user_id} | {message[:50]}")


# كلمات بتدل إن العميل بيكمل كلام على صنف اتكلمنا عنه ("سعره كام؟")
FOLLOW_UP_WORDS = {"ده", "دي", "دا", "دول", "سعره", "سعرها", "منه", "منها", "فيه", "فيها",
                   "غيره", "غيرها", "نفسه", "نفسها", "كمان", "التاني", "الكبير", "الصغير"}


def answer(message: str, user_id: str = "local"):
    """بيرجع (الرد، اتجاوب؟). نفس الشكل القديم، فالموقع وواتساب والتطبيق ما اتغيروش."""
    message = message.strip()
    if not normalize(message):
        return EMPTY_MESSAGE, True

    session = conversation.get(user_id)
    reply, answered = _decide(message, user_id, session)
    session.add("user", message)     # بنحفظ الرسالة بعد الرد (الـ history بيكون اللي قبلها)
    session.add("bot", reply)
    return reply, answered


def _lookup_with_context(message, session):
    """بيدور في المنيو، ولو الرسالة كمالة لكلام قبلها بيضيف اسم آخر صنف اتكلمنا عنه."""
    own = menu_search.lookup(message)
    words = normalize(message).split()
    if session.last_items and len(words) <= 6:
        # تحية أو شكر أو تواصل... مش كمالة على الصنف (ماعدا "بكام" لأنها بتسأل عن سعر الصنف اللي فات)
        intent_name, _ = keyword_matcher.find_intent(message)
        if intent_name not in (None, "price"):
            return own
        starts_with_and = len(words[0]) > 1 and words[0].startswith("و")   # "وبكام" "وكام"
        has_pronoun = any(w in FOLLOW_UP_WORDS for w in words)
        if starts_with_and or has_pronoun or not own.is_menu_question:
            combined = menu_search.lookup(session.last_items[0].name + " " + message)
            if combined.is_menu_question:
                return combined
    return own


def _decide(message, user_id, session):
    first_message = session.is_new

    # 1) المنيو
    menu = _lookup_with_context(message, session)

    # العروض بشكل عام: بنعرضها من المنيو ونفتح الكلام (العرض المحدد بيكمل على مسار السعر)
    if menu_search.is_offers_question(message) and (not menu.is_menu_question or menu.total_matches > 5):
        offers = menu_search.offers_answer()
        if offers:
            _trace("offers", user_id, message)
            return offers, True

    if menu.is_menu_question:
        session.last_items = menu.items[:3]
        session.unclear = 0
        if menu.price_intent:
            _trace("menu-price", user_id, message)
            return menu_search.format_answer(menu), True

    # 2) الكلمات المفتاحية (بنتخطاها لو السؤال عن صنف معين)
    if not menu.is_menu_question:
        name, reply = keyword_matcher.find_intent(message)
        if reply:
            if name == "greeting" and not first_message:
                reply = GREETING_AGAIN    # الترحيب في أول المحادثة بس
            _trace(f"intent:{name}", user_id, message)
            return reply, True

    # 3) Gemini
    if not gemini_client.is_enabled():
        return _unanswered(menu, message, "no_api_key", user_id, session)
    if not rate_limiter.allow(user_id):
        return _unanswered(menu, message, "rate_limit", user_id, session)

    reply, reason = gemini_client.ask(message, menu_search.context_for(menu),
                                      session.history(), first_message)
    if reply:
        session.unclear = 0
        _trace(f"gemini (history={len(session.history())})", user_id, message)
        return reply, True
    return _unanswered(menu, message, reason, user_id, session)


def _unanswered(menu, message, reason, user_id, session):
    _trace(f"unanswered:{reason}", user_id, message)
    # Gemini مش متاح بس الإجابة في المنيو
    if menu.is_menu_question:
        return menu_search.format_answer(menu), True
    # العميل وصل لحد الاستخدام: مش نقص معرفة، فمنسجلهوش
    if reason == "rate_limit":
        return RATE_LIMITED, True

    log_unanswered(message, reason, user_id)    # الإكسل (الداشبورد الحالية)
    store.record_question(message, reason, user_id)   # SQLite + تجميع المتشابه

    if reason in ("error", "no_api_key"):
        return TECHNICAL_PROBLEM, False   # مشكلة تقنية، مش عدم فهم

    session.unclear += 1
    if session.unclear == 1:
        return CLARIFY, True      # أول مرة: نستوضح بدل ما نعتذر
    return FALLBACK, False


def get_reply(message: str, ip: str = "local") -> str:
    return answer(message, ip)[0]
