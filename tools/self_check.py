import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chatbot.data import messages
from chatbot.services import gemini_client, rate_limiter, reply_engine, store
from chatbot.services.reply_engine import answer

store.DB_FILE = Path(tempfile.mkdtemp()) / "selfcheck.db"   # قاعدة مؤقتة
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(("✅ " if ok else "❌ ") + name + ("" if ok else f"\n     ← {detail}"))


calls = []


def fake_ask(message, menu_context="", history=None, first_message=True):
    calls.append({"message": message, "history": history or [], "first": first_message})
    if "المناخ" in message or "غريب" in message:
        return None, "unsure"
    return "رد تجريبي من Gemini", "ok"


with patch.object(gemini_client, "ask", side_effect=fake_ask), \
        patch.object(gemini_client, "is_enabled", return_value=True), \
        patch.object(rate_limiter, "allow", return_value=True), \
        patch.object(reply_engine, "log_unanswered"):          # منكتبش في ملف الإكسل الحقيقي

    print("\n--- الذاكرة والمحادثة ---")
    r1 = answer("بكام الزبادي اليوناني", "chk:1")[0]
    r2 = answer("وبكام ده", "chk:1")[0]
    check("بيفهم السؤال المتتابع (\"وبكام ده\" بعد ما اتكلمنا على صنف)", "36" in r1 and "36" in r2, r2[:80])
    r3 = answer("وبكام ده", "chk:2")[0]
    check("كل عميل ليه ذاكرة مستقلة (عميل تاني ماياخدش سياق الأول)", "36" not in r3, r3[:80])
    g1, g2 = answer("ازيك", "chk:3")[0], answer("ازيك", "chk:3")[0]
    check("الترحيب في أول المحادثة بس", "أهلاً بحضرتك" in g1 and "أهلاً بحضرتك" not in g2, g2)
    answer("عايز اعرف عن الفريش", "chk:4")
    answer("وايه الفرق بينه وبين المعلب", "chk:4")
    last = calls[-1]
    answer("بكام الزبادي اليوناني", "chk:12")
    thanks = answer("شكرا", "chk:12")[0]
    check("\"شكراً\" بعد سؤال عن صنف بتتعامل كشكر مش كسؤال عن المنتج", "العفو" in thanks, thanks[:80])
    hello = answer("ازيك", "chk:12")[0]
    check("التحية في نص المحادثة بتتعامل كتحية (من غير ترحيب كامل)", hello == messages.GREETING_AGAIN, hello[:80])
    check("Gemini بيستلم المحادثة السابقة ويعرف إنها مش أول رسالة", last["first"] is False and len(last["history"]) >= 2,
          f"first={last['first']} history={len(last['history'])}")

    print("\n--- المحتوى ---")
    check("العروض: بيعرض عروض بأسعارها", all(w in answer("ايه العروض المميزة عندكم", "chk:5")[0] for w in ("بكل سرور", "جنيه", "بدل")))
    check("التعريف بالشركة", "2009" in answer("عرفني على شركة ريماس لاند", "chk:6")[0])
    order = answer("اقدر اطلب اوردر ازاي", "chk:7")[0]
    check("طرق الطلب: الخط الساخن والموقع والتطبيق والفروع", all(w in order for w in ("15446", "الموقع", "تطبيق", "فروعنا")), order)

    print("\n--- السؤال غير الواضح والتسجيل ---")
    first = answer("ايه رايكم في المناخ", "chk:8")
    second = answer("رايكم ايه في تغيير المناخ", "chk:8")
    check("أول مرة: \"مش متأكد إني فهمت قصدك، ممكن توضح أكتر\"", first == (messages.CLARIFY, True), str(first))
    check("تاني مرة: بيضيف الخط الساخن", "15446" in second[0] and second[1] is False, str(second))
    answer("تغيير المناخ ايه رايكم", "wa:201001112222")
    clusters = store.top_clusters(50)
    climate = [c for c in clusters if "المناخ" in c["label"]]
    check("الأسئلة المتشابهة اتجمعت في مجموعة واحدة (3 مرات)", len(climate) == 1 and climate[0]["count"] == 3,
          str([(c["label"], c["count"]) for c in clusters]))
    from contextlib import closing
    with closing(store.connect()) as db:
        channels = {r["channel"] for r in db.execute("SELECT channel FROM questions")}
    check("بيسجل القناة (واتساب / تطبيق)", {"whatsapp", "app"} <= channels or {"whatsapp", "web"} <= channels, str(channels))

    print("\n--- التعلم ---")
    before = len(store.top_clusters(100))
    answer("ايه الفرق بين الزبادي والرايب", "chk:9")
    check("ردود Gemini مش بتتحفظ كمعرفة لوحدها (التعلم من غير مراجعة ممنوع)", len(store.top_clusters(100)) == before)

with patch.object(gemini_client, "ask", return_value=(None, "error")), \
        patch.object(gemini_client, "is_enabled", return_value=True), \
        patch.object(rate_limiter, "allow", return_value=True), \
        patch.object(reply_engine, "log_unanswered"):
    print("\n--- لما Gemini يقع ---")
    check("سؤال عام: رسالة مشكلة مؤقتة مناسبة", "مشكلة مؤقتة" in answer("كلام غريب جدا", "chk:10")[0])
    check("سؤال عن صنف: بيجاوب من المنيو رغم وقوع Gemini", "زبادي يوناني" in answer("عندكم زبادي يوناني؟", "chk:11")[0])

passed = sum(results)
print(f"\nالنتيجة: {passed} من {len(results)} نجحوا")
print("ملحوظة: البوت لسه مابيتعلمش من المحادثات (المراجعة والـ RAG في المرحلتين 2 و3).")

if "--live" in sys.argv:
    if not gemini_client.is_enabled():
        sys.exit("مفيش GEMINI_API_KEY في .env")
    print("\n=== محادثة حقيقية مع Gemini (راجع الردود بعينك) ===")
    with patch.object(reply_engine, "log_unanswered"):
        replies = []
        for q in ["عايز اعرف الفرق بين الفريش والمعلب", "وايه الأنسب للأطفال منهم؟", "ايه رأيك في الطقس النهاردة؟"]:
            reply, ok = answer(q, "chk:live")
            replies.append(reply)
            print(f"\nالعميل: {q}\nالبوت : {reply}")
    check("الرد التاني مابيبدأش بترحيب", "أهلاً" not in replies[1][:25] and "اهلا" not in replies[1][:25], replies[1][:60])
