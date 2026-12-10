# المخ: بيقرر البوت يرد إزاي. الترتيب:
#   1) سعر صنف محدد        -> رد مباشر من المنيو (المنيو هو المرجع الوحيد للأسعار)
#   2) إجابة معتمدة قوية   -> بيرد بيها زي ما المسؤول اعتمدها (قاعدة المعرفة / RAG)
#   3) العروض              -> من المنيو
#   4) كلمات مفتاحية        -> رد جاهز (والترحيب مرة واحدة بس في أول المحادثة)
#   5) Gemini               -> من معلومات الموقع + المنيو + الإجابات المعتمدة القريبة + سياق المحادثة
#   6) لو معرفش             -> سؤال توضيحي، وبعده الاعتذار. والسؤال بيتسجل ويتجمع مع المتشابه.
import os
import uuid

from chatbot.data.messages import (CLARIFY, EMPTY_MESSAGE, FALLBACK, GLOBAL_RATE_LIMITED,
                                   GREETING_AGAIN, RATE_LIMITED, TECHNICAL_PROBLEM)
from chatbot.services import (conversation, feedback_detector, gemini_client, keyword_matcher,
                              knowledge_base, menu_search, rate_limiter, store, supabase_client)
from chatbot.services.text_utils import normalize

# للمراجعة: شغّل CHAT_DEBUG=1 وهتشوف في التيرمينال مين رد على كل رسالة (المنيو / معرفة / نية جاهزة / Gemini ...)
DEBUG = os.getenv("CHAT_DEBUG") == "1"


def _trace(path, user_id, message):
    if DEBUG:
        print(f"[chat] {path:<26} | {user_id} | {message[:50]}")


# كلمات بتدل إن العميل بيكمل كلام على صنف اتكلمنا عنه ("سعره كام؟")
FOLLOW_UP_WORDS = {"ده", "دي", "دا", "دول", "سعره", "سعرها", "منه", "منها", "فيه", "فيها",
                   "غيره", "غيرها", "نفسه", "نفسها", "كمان", "التاني", "الكبير", "الصغير"}


def _apply_implicit_feedback(user_id: str, message: str):
    """لو العميل رد بكلام بيدل على رضاه أو عدم رضاه عن آخر رد، بنسجل التقييم تلقائياً."""
    signal = feedback_detector.detect_reaction(message)
    if not signal:
        return
    last_ex = store.get_last_exchange(user_id)
    if not last_ex or int(last_ex.get("rating") or 0) != 0:
        return
    comment = message if signal < 0 else ""
    store.record_feedback(last_ex["id"], signal, comment=comment)
    supabase_client.update_message_feedback(last_ex["id"], signal, comment=comment)
    _trace(f"implicit-feedback:{signal:+d}", user_id, message)


def answer_detailed(message: str, user_id: str = "local", client_ip: str = "", session_id: str = "") -> dict:
    """بيرجع dict كامل: reply, answered, session_id, source, message_id."""
    message = message.strip()
    session = conversation.get(user_id, session_id=session_id)
    if not normalize(message):
        return {
            "reply": EMPTY_MESSAGE, "answered": True, "session_id": session.session_id,
            "source": "empty", "message_id": "",
        }

    _apply_implicit_feedback(user_id, message)
    meta = {"kb_id": None, "cluster_id": None}
    reply, answered, source = _decide(message, user_id, session, client_ip, meta)
    msg_id = uuid.uuid4().hex[:16]
    conversation.persist_turn(session, user_id, message, reply, source, message_id=msg_id)
    store.log_exchange(
        msg_id, session.session_id, user_id, message, reply, source,
        kb_id=meta["kb_id"], cluster_id=meta["cluster_id"],
    )
    return {
        "reply": reply, "answered": answered, "session_id": session.session_id,
        "source": source, "message_id": msg_id,
    }


def answer(message: str, user_id: str = "local", client_ip: str = ""):
    """بيرجع (الرد، اتجاوب؟). نفس الشكل القديم، فالموقع وواتساب والتطبيق ما اتغيروا."""
    res = answer_detailed(message, user_id=user_id, client_ip=client_ip)
    return res["reply"], res["answered"]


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


def _decide(message, user_id, session, client_ip="", meta=None):
    meta = meta if meta is not None else {}
    first_message = session.is_new

    menu = _lookup_with_context(message, session)
    if menu.is_menu_question:
        session.last_items = menu.items[:3]
        session.unclear = 0
    generic_offers = menu_search.is_offers_question(message) and (not menu.is_menu_question or menu.total_matches > 5)

    # 1) سعر صنف محدد: المنيو هو المرجع الوحيد للأسعار (حتى لو فيه إجابة معتمدة قريبة)
    if menu.is_menu_question and menu.price_intent and not generic_offers:
        _trace("menu-price", user_id, message)
        return menu_search.format_answer(menu), True, "menu-price"

    # 2) إجابة معتمدة من المسؤول (RAG): لو التشابه قوي بنرد بيها زي ما هي
    kb = knowledge_base.search(message)
    if kb and kb[0].score >= knowledge_base.DIRECT_LIMIT:
        store.kb_hit(kb[0].entry["id"])
        meta["kb_id"] = kb[0].entry["id"]
        meta["cluster_id"] = kb[0].entry.get("cluster_id")
        session.unclear = 0
        _trace(f"kb ({kb[0].score})", user_id, message)
        return kb[0].entry["answer"], True, "kb"

    # 3) العروض بشكل عام: من المنيو (العرض المحدد بيكمل على مسار السعر)
    if generic_offers:
        offers = menu_search.offers_answer()
        if offers:
            _trace("offers", user_id, message)
            return offers, True, "offers"

    # 4) الكلمات المفتاحية (بنتخطاها لو السؤال عن صنف معين، أو لو فيه إجابة معتمدة قريبة: Gemini يستخدمها)
    kb_related = bool(kb) and kb[0].score >= knowledge_base.CONTEXT_LIMIT
    if not menu.is_menu_question and not kb_related:
        name, reply = keyword_matcher.find_intent(message)
        if reply:
            if name == "greeting" and not first_message:
                reply = GREETING_AGAIN    # الترحيب في أول المحادثة بس
            _trace(f"intent:{name}", user_id, message)
            return reply, True, f"intent:{name}"

    # 5) Gemini: ومعاه المنيو والإجابات المعتمدة القريبة
    if not gemini_client.is_enabled():
        return _unanswered(menu, kb, message, "no_api_key", user_id, session, meta)
    limit_status = rate_limiter.check(user_id, client_ip)
    if limit_status != "ok":
        return _unanswered(menu, kb, message, limit_status, user_id, session, meta)

    context = menu_search.context_for(menu)
    kb_context = knowledge_base.context_for(kb)
    if kb_context:
        context += "\n\n" + kb_context
    reply, reason = gemini_client.ask(message, context, session.history(), first_message)
    if reply:
        session.unclear = 0
        # بنسجل الرد للمراجعة بس: مبيبقاش معرفة إلا لو المسؤول اعتمده (أو لو خد تقييمات إيجابية كافية)
        meta["cluster_id"] = store.record_gemini_answer(message, reply, user_id)
        _trace(f"gemini (history={len(session.history())})", user_id, message)
        return reply, True, "gemini"
    return _unanswered(menu, kb, message, reason, user_id, session, meta)


def _unanswered(menu, kb, message, reason, user_id, session, meta=None):
    meta = meta if meta is not None else {}
    _trace(f"unanswered:{reason}", user_id, message)

    # Gemini مش متاح بس الإجابة في المنيو
    if menu.is_menu_question:
        return menu_search.format_answer(menu), True, "menu-fallback"
    # Gemini مش متاح بس عندنا إجابة معتمدة قريبة
    if kb and kb[0].score >= knowledge_base.FALLBACK_LIMIT:
        store.kb_hit(kb[0].entry["id"])
        meta["kb_id"] = kb[0].entry["id"]
        meta["cluster_id"] = kb[0].entry.get("cluster_id")
        return kb[0].entry["answer"], True, "kb-fallback"
    # العميل أو السيرفر وصل لحد الاستخدام: مش نقص معرفة، فمنسجلهوش عشان الهجوم مايملاش القاعدة
    if reason == "global_rate_limit":
        return GLOBAL_RATE_LIMITED, True, "global_rate_limit"
    if reason == "rate_limit":
        return RATE_LIMITED, True, "rate_limit"

    meta["cluster_id"] = store.record_question(message, reason, user_id)   # بيتسجل في SQLite ويتجمع مع المتشابه

    if reason in ("error", "no_api_key"):
        return TECHNICAL_PROBLEM, False, f"error:{reason}"   # مشكلة تقنية، مش عدم فهم

    session.unclear += 1
    if session.unclear == 1:
        return CLARIFY, True, "clarify"      # أول مرة: نستوضح بدل ما نعتذر
    return FALLBACK, False, "fallback"


def get_reply(message: str, ip: str = "local", client_ip: str = "") -> str:
    return answer(message, ip, client_ip)[0]
