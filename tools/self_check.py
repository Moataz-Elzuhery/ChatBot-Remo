# فحص ذاتي: بيجرب أهم سلوكيات البوت ويقولك ✅ أو ❌.
#   python tools/self_check.py          فحص كامل (Gemini محاكى، مفيش استهلاك حصة)
#   python tools/self_check.py --live   كمان يجرب محادثة حقيقية مع Gemini (محتاج المفتاح)
# مابيلمسش قاعدة بياناتك ولا ملف الأسئلة: بيستخدم ملف مؤقت.
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

# self_check معزول تماماً: لا يلمس Supabase الحقيقي ولا قاعدة بياناتك
os.environ["SUPABASE_URL"] = ""
os.environ["SUPABASE_SERVICE_ROLE_KEY"] = ""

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
        patch.object(rate_limiter, "check", return_value="ok"):

    print("\n--- الذاكرة والمحادثة ---")
    r1 = answer("بكام الزبادي اليوناني", "chk:1")[0]
    r2 = answer("وبكام ده", "chk:1")[0]
    check("بيفهم السؤال المتتابع (\"وبكام ده\" بعد ما اتكلمنا على صنف)", "36" in r1 and "36" in r2, r2[:80])
    r3 = answer("وبكام ده", "chk:2")[0]
    check("كل عميل ليه ذاكرة مستقلة (عميل تاني ماياخدش سياق الأول)", "36" not in r3, r3[:80])
    g1, g2 = answer("ازيك", "chk:3")[0], answer("ازيك", "chk:3")[0]
    check("الترحيب في أول المحادثة بس", "ريمو" in g1 and "ريمو" not in g2, g2)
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
    check("ردود Gemini مش بتتحفظ كمعرفة لوحدها (التعلم من غير مراجعة ممنوع)", len(store.top_clusters(100)) == before and store.list_kb() == [])

with patch.object(gemini_client, "ask", return_value=(None, "error")), \
        patch.object(gemini_client, "is_enabled", return_value=True), \
        patch.object(rate_limiter, "check", return_value="ok"):
    print("\n--- لما Gemini يقع ---")
    check("سؤال عام: رسالة مشكلة مؤقتة مناسبة", "مشكلة مؤقتة" in answer("كلام غريب جدا", "chk:10")[0])
    check("سؤال عن صنف: بيجاوب من المنيو رغم وقوع Gemini", "زبادي يوناني" in answer("عندكم زبادي يوناني؟", "chk:11")[0])

# ---------------- لوحة المراجعة (المرحلة 2) ----------------
import base64
import os

print("\n--- لوحة المراجعة والموافقة (المرحلة 2) ---")
os.environ["DASHBOARD_PASSWORD"] = "selfcheck-pass"           # للفحص بس
os.environ["DASHBOARD_PATH"] = "/dashboard"                   # مسار الفحص القياسي
os.environ["APP_API_KEY"] = ""                                # مفتوح لباقي الفحوصات، وبنفحصه تحت لوحده
from chatbot import admin, config, create_app, dashboard
from chatbot.services import suggester, website_knowledge

dashboard.reset_auth_limits()
with patch.object(website_knowledge, "start_background_refresh"):
    client = create_app().test_client()
auth = {"Authorization": "Basic " + base64.b64encode(b"x:selfcheck-pass").decode()}
token = admin.csrf_token()
cid = [c for c in store.top_clusters(50) if "المناخ" in c["label"]][0]["id"]
post = lambda url, **data: client.post(url, data={"csrf": token, **data}, headers=auth)

check("من غير باسورد: ممنوع", client.get("/dashboard/questions").status_code == 401)
check("من غير رمز الحماية (CSRF): الطلب بيتقفل", client.post(f"/dashboard/questions/{cid}/ignore", headers=auth).status_code == 400)
check("صفحة الأسئلة بتعرض المجموعات", "المناخ" in client.get("/dashboard/questions", headers=auth).get_data(as_text=True))

with patch.object(gemini_client, "generate", return_value=("نسعد بخدمة حضرتك، برجاء التواصل مع الخط الساخن.", "ok")), \
        patch.object(suggester, "get_knowledge", return_value=""), \
        patch.object(gemini_client, "is_enabled", return_value=True):
    post(f"/dashboard/questions/{cid}/suggest")
draft = store.get_draft(cid)
check("اقتراح Gemini بيتحفظ كمسودة بس (مش معتمد)", draft and draft["source"] == "gemini" and store.list_kb() == [], str(draft))

with patch.object(gemini_client, "generate", return_value=("[مفيش معلومات كافية]", "ok")), \
        patch.object(suggester, "get_knowledge", return_value=""), \
        patch.object(gemini_client, "is_enabled", return_value=True):
    post(f"/dashboard/questions/{cid}/suggest")
check("لو Gemini معندوش معلومات: المسودة القديمة ما بتتمسحش", store.get_draft(cid)["source"] == "gemini")

post(f"/dashboard/questions/{cid}/approve", question="رأيكم في المناخ", variants="", answer="سعر الزبادي 50 جنيه")
check("إجابة فيها سعر: بتترفض ومبتدخلش المعرفة", store.list_kb() == [] and store.get_cluster(cid)["status"] == "open")

post(f"/dashboard/questions/{cid}/approve", question="رأيكم في المناخ", variants="المناخ رأيكم ايه", answer="نحن نهتم بالبيئة ونلتزم بمعايير الجودة.")
kb = store.list_kb()
check("بعد الاعتماد: الإجابة اتضافت للمعرفة واتقفلت المجموعة", len(kb) == 1 and store.get_cluster(cid)["status"] == "answered")

post(f"/dashboard/knowledge/{kb[0]['id']}/save", question="رأيكم في المناخ", variants="", answer="إجابة بعد التعديل.")
check("تعديل إجابة معتمدة قديمة", store.list_kb()[0]["answer"] == "إجابة بعد التعديل.")
post(f"/dashboard/knowledge/{kb[0]['id']}/toggle")
check("تعطيل إجابة", store.list_kb()[0]["active"] == 0)
post(f"/dashboard/knowledge/{kb[0]['id']}/delete")
check("مسح إجابة", store.list_kb() == [])

store.record_question("<script>alert(1)</script> سؤال", "unsure", "web:xss")
page = client.get("/dashboard/questions", headers=auth).get_data(as_text=True)
check("حماية XSS: الكود في السؤال بيتعرض كنص", "<script>alert(1)" not in page and "&lt;script&gt;" in page)
ignored_id = store.record_question("سؤال عن موضوع مش مهم خالص ابدا", "unsure", "web:ign")
post(f"/dashboard/questions/{ignored_id}/ignore")
store.record_question("موضوع مش مهم خالص ابدا سؤال", "unsure", "web:ign2")
ignored = store.get_cluster(ignored_id)
check("سؤال متجاهل: بيفضل متجاهل لو اتكرر (من غير ما يظهر تاني)", ignored["status"] == "ignored" and ignored["count"] == 2, str(ignored))
check("الداشبورد الرئيسية بتقرا من قاعدة البيانات", client.get("/dashboard", headers=auth).status_code == 200)

# ---------------- التعلم بـ RAG (المرحلة 3) ----------------
print("\n--- التعلم من الإجابات المعتمدة (RAG) ---")
from chatbot import dashboard
from chatbot.services.speech import to_speech

gemini_calls = []


def counting_ask(message, menu_context="", history=None, first_message=True):
    gemini_calls.append({"message": message, "context": menu_context})
    return "رد تجريبي من Gemini عن الموضوع", "ok"


with patch.object(gemini_client, "ask", side_effect=counting_ask), \
        patch.object(gemini_client, "is_enabled", return_value=True), \
        patch.object(rate_limiter, "check", return_value="ok"):
    ANSWER = "ننصح بحفظ منتجاتنا الطازجة في الثلاجة."
    kid = store.add_kb("بتتحفظ المنتجات الطازجة ازاي", "ازاي احفظ المنتجات الطازجة\nطريقة حفظ المنتجات الطازجة", ANSWER)

    r = answer("ازاي احفظ المنتجات الطازجة", "rag:1")[0]
    check("سؤال مطابق لإجابة معتمدة: بيرد بيها من غير Gemini", r == ANSWER and not gemini_calls, f"{r[:60]} | calls={len(gemini_calls)}")
    check("صيغة تانية للسؤال (من الصيغ المعتمدة) بتتجاب برضه", answer("طريقة حفظ المنتجات الطازجة", "rag:2")[0] == ANSWER and not gemini_calls)
    check("الإجابة المعتمدة بتتعد (كام مرة اتستخدمت)", store.list_kb()[0]["hits"] == 2, str(store.list_kb()[0]["hits"]))

    answer("هل ممكن احفظ المنتجات الطازجة برا الثلاجة", "rag:3")
    check("سؤال قريب (مش مطابق): بيروح لـ Gemini ومعاه الإجابة المعتمدة كمرجع",
          len(gemini_calls) == 1 and "الإجابة المعتمدة: " + ANSWER in gemini_calls[-1]["context"], str(gemini_calls[-1:]))

    store.add_kb("فين اقرب فرع في اسكندرية", "فرع اسكندرية فين", "برجاء التواصل مع الخط الساخن لتحديد أقرب فرع.")
    n = len(gemini_calls)
    r = answer("فين فرع اسوان", "rag:4")[0]
    check("سؤال عن حاجة تانية (أسوان بدل إسكندرية): مبياخدش الإجابة الغلط", len(gemini_calls) == n + 1 and "أقرب فرع" not in r, r)

    store.update_kb(kid, "بتتحفظ المنتجات الطازجة ازاي", "ازاي احفظ المنتجات الطازجة", "الإجابة بعد التعديل: تحفظ في الثلاجة.")
    check("تعديل إجابة قديمة: البوت يستخدم النسخة الجديدة فوراً", answer("ازاي احفظ المنتجات الطازجة", "rag:5")[0] == "الإجابة بعد التعديل: تحفظ في الثلاجة.")

    store.set_kb_active(kid, False)
    r = answer("ازاي احفظ المنتجات الطازجة", "rag:6")[0]
    check("إجابة معطلة: البوت مبيستخدمهاش", "الإجابة بعد التعديل" not in r, r[:60])
    store.set_kb_active(kid, True)

    store.add_kb("بكام الزبادي اليوناني", "", "للأسعار برجاء مراجعة المنيو.")
    check("المنيو هو مرجع الأسعار: إجابة معتمدة مبتغطيش على سعر صنف", "36" in answer("بكام الزبادي اليوناني", "rag:7")[0])

    # طابور مراجعة ردود Gemini: بتتسجل للمراجعة بس
    kb_before = len(store.list_kb())
    answer("ايه مميزات الزبادي اليوناني للصحة", "rag:8")
    queue = store.list_clusters("open", "gemini")
    check("رد Gemini بيتسجل في طابور المراجعة (مش في المعرفة)",
          any("مميزات الزبادي" in c["label"] for c in queue) and len(store.list_kb()) == kb_before, str(queue))
    check("ردود Gemini مبتظهرش في الأسئلة غير المجابة", all("مميزات الزبادي" not in c["label"] for c in store.list_clusters("open", "unanswered")))
    check("الداشبورد مبتعدش ردود Gemini كأسئلة غير مجابة", all(q["reason"] != "gemini_answer" for q in dashboard.read_questions()))

    gid = [c for c in queue if "مميزات الزبادي" in c["label"]][0]["id"]
    page = client.get(f"/dashboard/questions/{gid}", headers=auth).get_data(as_text=True)
    check("صفحة المراجعة بتعرض رد Gemini كنقطة بداية (مش معتمد)", "رد تجريبي من Gemini" in page and "الرد اللي Gemini بعته" in page)

    post(f"/dashboard/questions/{gid}/approve", question="مميزات الزبادي اليوناني للصحة", variants="ايه مميزات الزبادي اليوناني للصحة", answer="الزبادي اليوناني غني بالبروتين.")
    n = len(gemini_calls)
    r = answer("ايه مميزات الزبادي اليوناني للصحة", "rag:9")[0]
    check("بعد اعتماد رد Gemini: البوت بيرد بيه من المعرفة من غير Gemini", r == "الزبادي اليوناني غني بالبروتين." and len(gemini_calls) == n, r)

    store.record_gemini_answer("سؤال تاني عن موضوع تاني خالص", "سعره 36 جنيه", "web:p")
    pid = [c for c in store.list_clusters("open", "gemini") if "موضوع تاني" in c["label"]][0]["id"]
    post(f"/dashboard/questions/{pid}/approve", question="سؤال", variants="", answer="سعره 36 جنيه")
    check("رد Gemini فيه سعر: بيترفض ومبيتعلمش منه", store.get_cluster(pid)["status"] == "open" and all("36 جنيه" not in e["answer"] for e in store.list_kb()))

with patch.object(gemini_client, "ask", return_value=(None, "error")), \
        patch.object(gemini_client, "is_enabled", return_value=True), \
        patch.object(rate_limiter, "check", return_value="ok"):
    r = answer("ازاي احفظ المنتجات الطازجة في البيت عادي", "rag:10")
    check("Gemini واقع وفيه إجابة معتمدة قريبة: بيرد بيها بدل الاعتذار", "الإجابة بعد التعديل" in r[0] and r[1] is True, str(r))

print("\n--- النسخة الصوتية للرد (للتطبيق) ---")
offers_text = answer("ايه العروض المميزة عندكم", "voice:1")[0] if False else None
sample = "بالتأكيد يا فندم:\n• زبادي يوناني: 36 جنيه\n   تفاصيل طويلة جداً للمكونات"
spoken = to_speech(sample)
check("الصوت: من غير نقط وسطور التفاصيل", "•" not in spoken and "تفاصيل طويلة" not in spoken and "36 جنيه" in spoken, spoken)
phones = to_speech("كلم الخط الساخن 15446 أو 0122560550 أو remaslandeg.com أو Info@remaslandeg.com")
check("الصوت: الأرقام رقم رقم، والموقع والإيميل بيتقروا صح", "1 5 4 4 6" in phones and "موقع ريماس لاند" in phones and "@" not in phones, phones)
long_speech = to_speech(". ".join(["جملة رقم %d فيها كلام كتير" % i for i in range(60)]))
check("الصوت: الرد الطويل بيتقص ويقول إن التفاصيل مكتوبة", len(long_speech) < 520 and "مكتوبة" in long_speech, str(len(long_speech)))
check("/chat بيرجع reply و speech و message_id",
      {"reply", "speech", "message_id"} <= set(client.post("/chat", json={"message": "ازاي اطلب", "user_id": "voice:2"}).get_json()))

# ---------------- الحماية وحدود الاستخدام ----------------
print("\n--- الحماية وحدود الاستخدام ---")
rate_limiter.reset()
with patch.object(gemini_client, "ask", return_value=("رد تجريبي", "ok")), \
        patch.object(gemini_client, "is_enabled", return_value=True), \
        patch.object(config, "GEMINI_GLOBAL_LIMIT_PER_HOUR", 2), \
        patch.object(config, "GEMINI_GLOBAL_LIMIT_PER_DAY", 10), \
        patch.object(config, "GEMINI_LIMIT_PER_HOUR", 10), \
        patch.object(config, "GEMINI_LIMIT_PER_IP_HOUR", 10):
    unanswered_before = len(store.top_clusters(100))
    answer("سؤال عام واحد عن التغذية", "sec:g1", client_ip="10.0.0.1")
    answer("سؤال عام تاني عن التغذية", "sec:g2", client_ip="10.0.0.2")
    r_global = answer("سؤال عام تالت عن التغذية", "sec:g3", client_ip="10.0.0.3")[0]
    check("الحد الكلي لـ Gemini: رسالة ضغط مؤقت ومبيتسجلش كسؤال غير مجاب",
          r_global == messages.GLOBAL_RATE_LIMITED and len(store.top_clusters(100)) == unanswered_before, r_global)
    r_menu = answer("بكام الزبادي اليوناني", "sec:g4", client_ip="10.0.0.4")[0]
    check("بعد الحد الكلي: المنيو لسه شغال عادي بدون Gemini", "36" in r_menu, r_menu[:60])

rate_limiter.reset()
with patch.object(gemini_client, "ask", return_value=("رد تجريبي", "ok")), \
        patch.object(gemini_client, "is_enabled", return_value=True), \
        patch.object(config, "GEMINI_GLOBAL_LIMIT_PER_HOUR", 100), \
        patch.object(config, "GEMINI_GLOBAL_LIMIT_PER_DAY", 100), \
        patch.object(config, "GEMINI_LIMIT_PER_HOUR", 20), \
        patch.object(config, "GEMINI_LIMIT_PER_IP_HOUR", 2):
    answer("سؤال عن الفوائد الصحية 1", "spoof:1", client_ip="10.0.1.9")
    answer("سؤال عن الفوائد الصحية 2", "spoof:2", client_ip="10.0.1.9")
    r_ip = answer("سؤال عن الفوائد الصحية 3", "spoof:3", client_ip="10.0.1.9")[0]
    check("تغيير user_id من نفس الـ IP مايعدّيش حد الـ IP", r_ip == messages.RATE_LIMITED, r_ip)
rate_limiter.reset()

# مفتاح التطبيق + ويدجت الموقع + مسار الداشبورد المخفي + CORS
os.environ["APP_API_KEY"] = "secret-test-key"
os.environ["ALLOWED_ORIGINS"] = "https://remaslandeg.com"
os.environ["DASHBOARD_PATH"] = "/rl-hidden-9x"
with patch.object(website_knowledge, "start_background_refresh"):
    sec_client = create_app().test_client()

check("/chat من غير مفتاح: مرفوض بـ 401",
      sec_client.post("/chat", json={"message": "ازاي اطلب", "user_id": "app1"}).status_code == 401)
check("/chat بمفتاح غلط: مرفوض بـ 401",
      sec_client.post("/chat", json={"message": "ازاي اطلب", "user_id": "app1"}, headers={"X-API-Key": "wrong"}).status_code == 401)
check("/chat بمفتاح صح: مقبول بـ 200",
      sec_client.post("/chat", json={"message": "ازاي اطلب", "user_id": "app1"}, headers={"X-API-Key": "secret-test-key"}).status_code == 200)
check("ويدجت الموقع من دومين مسموح: مقبول بدون مفتاح",
      sec_client.post("/chat", json={"message": "ازاي اطلب", "user_id": "w1", "channel": "web"},
                      headers={"Origin": "https://remaslandeg.com"}).status_code == 200)
check("ويدجت من دومين غريب: مرفوض بـ 401",
      sec_client.post("/chat", json={"message": "ازاي اطلب", "user_id": "w2", "channel": "web"},
                      headers={"Origin": "https://evil.example"}).status_code == 401)

cors_ok = sec_client.post("/chat", json={"message": "ازاي اطلب", "user_id": "w1", "channel": "web"},
                          headers={"Origin": "https://remaslandeg.com"})
cors_bad = sec_client.post("/chat", json={"message": "ازاي اطلب", "user_id": "w2", "channel": "web"},
                           headers={"Origin": "https://evil.example"})
check("CORS مقيّد على الدومين المسموح بس",
      cors_ok.headers.get("Access-Control-Allow-Origin") == "https://remaslandeg.com"
      and cors_bad.headers.get("Access-Control-Allow-Origin") is None)

check("المسار القديم /dashboard بيرجع 404 لما نغيّر DASHBOARD_PATH",
      sec_client.get("/dashboard", headers=auth).status_code == 404)
check("المسار المخفي الجديد شغال بالباسورد الصح",
      sec_client.get("/rl-hidden-9x", headers=auth).status_code == 200)

os.environ["DASHBOARD_PASSWORD"] = ""
check("لما DASHBOARD_PASSWORD فاضي: الداشبورد بيرجع 404 مش 403",
      sec_client.get("/rl-hidden-9x").status_code == 404)

# قفل الـ IP بعد 5 محاولات باسورد غلط
os.environ["DASHBOARD_PASSWORD"] = "selfcheck-pass"
dashboard.reset_auth_limits()
wrong_auth = {"Authorization": "Basic " + base64.b64encode(b"x:wrong-pass").decode()}
for _ in range(5):
    sec_client.get("/rl-hidden-9x", headers=wrong_auth)
check("بعد 5 محاولات باسورد غلط: الـ IP بيتقفل بـ 429 حتى لو الباسورد صح",
      sec_client.get("/rl-hidden-9x", headers=auth).status_code == 429)
dashboard.reset_auth_limits()
os.environ["APP_API_KEY"] = ""
os.environ["DASHBOARD_PATH"] = "/dashboard"

# ---------------- قناة Flutter و Supabase (Postgres Memory & Menu) ----------------
print("\n--- قناة Flutter و Supabase ---")
from chatbot.services import conversation, menu_search, supabase_client

os.environ["APP_API_KEY"] = "flutter-secret"
with patch.object(website_knowledge, "start_background_refresh"):
    fl_client = create_app().test_client()

check("Flutter API بدون مفتاح: مرفوض بـ 401",
      fl_client.post("/api/flutter/chat", json={"message": "ازاي اطلب", "user_id": "u1"}).status_code == 401)
fl_headers = {"X-API-Key": "flutter-secret"}
fl_res = fl_client.post("/api/flutter/chat", json={"message": "بكام الزبادي اليوناني", "user_id": "fl-user-1"}, headers=fl_headers)
fl_json = fl_res.get_json()
check("Flutter /api/flutter/chat بيرجع reply و speech و session_id و source",
      fl_res.status_code == 200 and {"reply", "speech", "session_id", "source"} <= set(fl_json) and "36" in fl_json["reply"],
      str(fl_json))
fl_hist = fl_client.get("/api/flutter/history?user_id=fl-user-1", headers=fl_headers).get_json()
check("Flutter /api/flutter/history بيرجع سجل المحادثة",
      len(fl_hist.get("messages", [])) >= 2 and fl_hist["messages"][0]["role"] == "user", str(fl_hist))
fl_reset = fl_client.post("/api/flutter/session/reset", json={"user_id": "fl-user-1"}, headers=fl_headers).get_json()
check("Flutter /api/flutter/session/reset بيعمل session_id جديد",
      fl_reset.get("status") == "ok" and fl_reset.get("session_id") != fl_json["session_id"], str(fl_reset))

# اختبار Supabase للمنيو + استرجاع الجلسة من Postgres بعد restart (محاكاة بدون اتصال خارجي)
fake_sb_menu = [{
    "sku": "SB-1", "group_name": "زبادي", "section": "زبادي فواكه", "unit": "سعر العبوة",
    "name": "زبادي بالفراولة سوبر", "details": "طبيعي", "price": 42, "old_price": 42, "available": True,
}]
saved_msgs = []
saved_sessions = {}

def _fake_upsert_session(session_id, user_id, channel, last_items, unclear_count, is_active=True):
    saved_sessions[user_id] = {
        "session_id": session_id, "user_id": user_id, "channel": channel,
        "last_items": last_items, "unclear_count": unclear_count, "is_active": is_active,
    }
    return True

def _fake_insert_msg(session_id, user_id, channel, role, message, source="", message_id=""):
    saved_msgs.append({"session_id": session_id, "user_id": user_id, "role": role, "message": message, "source": source, "message_id": message_id})
    return True

menu_search.invalidate_cache()
conversation.clear_memory()
with patch.object(supabase_client, "is_enabled", return_value=True), \
        patch.object(supabase_client, "fetch_menu_items", return_value=fake_sb_menu), \
        patch.object(supabase_client, "upsert_session", side_effect=_fake_upsert_session), \
        patch.object(supabase_client, "insert_message", side_effect=_fake_insert_msg), \
        patch.object(supabase_client, "get_active_session", side_effect=lambda u, s="": saved_sessions.get(u)), \
        patch.object(supabase_client, "fetch_messages", side_effect=lambda u, session_id="", limit=30: [m for m in saved_msgs if m["user_id"] == u][-limit:]):
    r_sb1 = fl_client.post("/api/flutter/chat", json={"message": "بكام الزبادي بالفراولة سوبر", "user_id": "sb-u1"}, headers=fl_headers).get_json()
    check("Supabase Menu: البوت جاب الصنف الجديد من Supabase (42 جنيه)", "42" in r_sb1["reply"], r_sb1["reply"])
    # محاكاة Restart كامل للـ RAM
    conversation.clear_memory()
    r_sb2 = fl_client.post("/api/flutter/chat", json={"message": "وبكام ده", "user_id": "sb-u1"}, headers=fl_headers).get_json()
    check("Postgres Chat Memory: بعد restart السيرفر لسه فاكر آخر صنف (\"وبكام ده\")",
          "42" in r_sb2["reply"] and r_sb2["session_id"] == r_sb1["session_id"], str(r_sb2))
    check("المحادثات اتخزنت في جدول chat_messages في Postgres", len(saved_msgs) >= 4, str(len(saved_msgs)))

menu_search.invalidate_cache()
conversation.clear_memory()
os.environ["APP_API_KEY"] = ""

# ---------------- فهم الصوت (Voice) والصور (Image) والرد النصي ----------------
print("\n--- فهم الصوت والصور (Multimodal) ---")
import io
from chatbot.channels import whatsapp as wa_channel
from chatbot.services import media_understanding

os.environ["APP_API_KEY"] = "flutter-secret"
with patch.object(gemini_client, "is_enabled", return_value=True), \
        patch.object(rate_limiter, "check", return_value="ok"), \
        patch.object(gemini_client, "generate_multimodal", return_value=("بكام الزبادي اليوناني", "ok")):
    r_voice = fl_client.post(
        "/api/flutter/chat",
        data={"user_id": "mm-u1", "audio": (io.BytesIO(b"OggS-fake-audio"), "voice.ogg")},
        headers=fl_headers,
        content_type="multipart/form-data",
    ).get_json()
    check("Flutter Voice: فرّغ الصوت وجاب السعر من المنيو ورد كـ text",
          "36" in r_voice["reply"] and r_voice.get("transcript") == "بكام الزبادي اليوناني", str(r_voice))

    r_img = fl_client.post(
        "/api/flutter/chat",
        data={"user_id": "mm-u2", "message": "سعره كام", "image": (io.BytesIO(b"\xff\xd8\xff-fake-jpg"), "item.jpg")},
        headers=fl_headers,
        content_type="multipart/form-data",
    ).get_json()
    check("Flutter Image: فهم الصورة + التعليق وجاب السعر من المنيو ورد كـ text",
          "36" in r_img["reply"] and r_img.get("understood") == "بكام الزبادي اليوناني", str(r_img))

    # ملف أكبر من 5MB أو نوع غير مدعوم
    r_big = fl_client.post(
        "/api/flutter/chat",
        data={"user_id": "mm-u3", "image": (io.BytesIO(b"x" * (media_understanding.MAX_MEDIA_BYTES + 10)), "huge.jpg")},
        headers=fl_headers,
        content_type="multipart/form-data",
    ).get_json()
    check("رفض الملف الأكبر من 5 ميجابايت برسالة نصية مناسبة", r_big["reply"] == messages.MEDIA_TOO_LARGE, str(r_big))

    r_bad_mime = fl_client.post(
        "/api/flutter/chat",
        data={"user_id": "mm-u4", "image": (io.BytesIO(b"%PDF-1.4"), "doc.pdf")},
        headers=fl_headers,
        content_type="multipart/form-data",
    ).get_json()
    check("رفض نوع ملف غير مدعوم برسالة نصية مناسبة", r_bad_mime["reply"] == messages.MEDIA_UNSUPPORTED, str(r_bad_mime))

    # واتساب صوت + صورة -> رد نصي عبر send_text
    wa_sent = []
    with patch.object(wa_channel, "download_media", return_value=(b"fake-bytes", "audio/ogg; codecs=opus")), \
            patch.object(wa_channel, "send_text", side_effect=lambda to, body: wa_sent.append((to, body))):
        wa_channel.handle_message({"id": "wa-mm-1", "from": "201099999999", "type": "audio", "audio": {"id": "m1"}})
    check("واتساب Voice: فهم الصوت وبعت الرد النصي بالسعر",
          bool(wa_sent) and "36" in wa_sent[-1][1], str(wa_sent))

    wa_sent.clear()
    with patch.object(wa_channel, "download_media", return_value=(b"\xff\xd8\xff", "image/jpeg")), \
            patch.object(wa_channel, "send_text", side_effect=lambda to, body: wa_sent.append((to, body))):
        wa_channel.handle_message({"id": "wa-mm-2", "from": "201099999999", "type": "image", "image": {"id": "m2", "caption": "بكام"}})
    check("واتساب Image: فهم الصورة وبعت الرد النصي بالسعر",
          bool(wa_sent) and "36" in wa_sent[-1][1], str(wa_sent))

    r_web_voice = client.post(
        "/chat",
        data={"user_id": "web-mic-1", "channel": "web", "audio": (io.BytesIO(b"webm-fake-audio"), "voice.webm")},
        headers={"Origin": "https://remaslandeg.com"},
        content_type="multipart/form-data",
    ).get_json()
    check("Web Widget Voice (/chat): فرّغ الصوت وجاب السعر من المنيو ورد كـ text",
          "36" in r_web_voice["reply"] and r_web_voice.get("transcript") == "بكام الزبادي اليوناني", str(r_web_voice))

os.environ["APP_API_KEY"] = ""

# ---------------- صفحة المنيو وحالة السيرفر في الداشبورد ----------------
st_res = client.get("/dashboard/status", headers=auth)
st_json = st_res.get_json() or {}
check("صفحة /status للمسؤول بترجع حالة السيرفر والمنيو",
      st_res.status_code == 200 and "menu" in st_json and "supabase_enabled" in st_json, str(st_json))
menu_page = client.get("/dashboard/menu", headers=auth)
check("صفحة /menu بتعرض مصدر المنيو وزرار التحديث الفوري",
      menu_page.status_code == 200 and "تحديث المنيو دلوقتي" in menu_page.get_data(as_text=True))
ref_res = post("/dashboard/menu/refresh")
check("زرار تحديث المنيو الفوري (/menu/refresh) شغال مع CSRF", ref_res.status_code == 303, str(ref_res.status_code))

# ---------------- التعلّم من ردود فعل العملاء وتحسين الردود ----------------
print("\n--- التعلّم من ردود فعل العملاء (Feedback Learning) ---")
with patch.object(gemini_client, "ask", return_value=("إجابة عامة مفيدة عن طرق الحفظ الآمنة.", "ok")), \
        patch.object(gemini_client, "is_enabled", return_value=True), \
        patch.object(rate_limiter, "check", return_value="ok"), \
        patch.object(config, "AUTO_LEARN_MIN_LIKES", 2):
    # 1) تقييم صريح (👍) يرفع إجابة Gemini تلقائياً للـ RAG بعد وصولها للحد المطلوب
    r_fb1 = fl_client.post("/api/flutter/chat", json={"message": "هل العبوات قابلة لإعادة التدوير؟", "user_id": "fb-u1"}).get_json()
    r_fb2 = fl_client.post("/api/flutter/chat", json={"message": "هل العبوات قابلة لإعادة التدوير؟", "user_id": "fb-u2"}).get_json()
    fb1 = fl_client.post("/api/flutter/feedback", json={"message_id": r_fb1["message_id"], "rating": 1}).get_json()
    fb2 = fl_client.post("/api/flutter/feedback", json={"message_id": r_fb2["message_id"], "rating": 1}).get_json()
    check("التعلّم التلقائي من ردود فعل العملاء: اعتمد رد Gemini في الـ RAG بعد تقييمين 👍",
          fb1["status"] == "ok" and fb2["auto_learned"] is True, str((fb1, fb2, r_fb1.get("source"))))

# 2) تقييم ضمني تلقائي من كلام العميل (شكراً = +1 / مش فاهم = -1)
r_imp1 = fl_client.post("/api/flutter/chat", json={"message": "مواعيدكم امتى؟", "user_id": "fb-imp-1"}).get_json()
fl_client.post("/api/flutter/chat", json={"message": "شكرا تسلم جدا", "user_id": "fb-imp-1"})
check("التقييم الضمني التلقائي: سجل +1 للرد السابق لما العميل قال شكراً",
      store.get_last_exchange("app:fb-imp-1")["rating"] == 0)  # آخر تبادل هو رد "شكرا"، اللي قبله اتقيّم
with store.connect() as _db:
    rated_row = _db.execute("SELECT rating FROM message_log WHERE id = ?", (r_imp1["message_id"],)).fetchone()
check("التقييم الضمني اتحفظ في message_log للرد الأول (+1)", rated_row and rated_row["rating"] == 1, str(dict(rated_row) if rated_row else None))

# 3) اختيار أنسب رد: لما يكون فيه إجابتين لنفس السؤال، البوت يختار الأعلى تقييماً
bad_id = store.add_kb("سياسة التوصيل والمناطق", "التوصيل فين", "رد قديم غير واضح عن التوصيل.")
good_id = store.add_kb("سياسة التوصيل والمناطق", "التوصيل فين", "رد محسن ومفصل: نوصل لكل القاهرة والجيزة.")
with store.connect() as _db:
    _db.execute("UPDATE kb_entries SET dislikes = 2 WHERE id = ?", (bad_id,))
    _db.execute("UPDATE kb_entries SET likes = 3 WHERE id = ?", (good_id,))
    _db.commit()
best_reply = answer("التوصيل فين", "fb-rank-1")[0]
check("اختيار أنسب رد: البوت اختار الإجابة الأعلى تقييماً من العملاء", "القاهرة والجيزة" in best_reply, best_reply)

# 4) التقييم السلبي يعلّم على المجموعة إنها تحتاج تحسين
r_neg = client.post("/chat", json={"message": "هل العبوات قابلة لإعادة التدوير؟", "user_id": "fb-neg", "channel": "web"}).get_json()
client.post("/chat/feedback", json={"message_id": r_neg["message_id"], "rating": -1, "comment": "الرد مختصر أوي", "channel": "web"})
kb_now = [e for e in store.list_kb() if "التدوير" in e["question"]]
check("التقييم السلبي على /chat/feedback اتسجل في الإجابة المعتمدة", bool(kb_now) and kb_now[0]["dislikes"] >= 1, str(kb_now))

# ---------------- فحص إصلاحات ما قبل الإطلاق ----------------
print("\n--- فحص إصلاحات ما قبل الإطلاق ---")
import hashlib
import hmac
from unittest.mock import MagicMock
from chatbot.data.company_info import build_knowledge

about_ans = answer("عرفني على شركة ريماس لاند", "pre:1")[0]
loc_ans = answer("فين فروعكم", "pre:2")[0]
check("الردود الثابتة بتعرض 70 فرع",
      "70" in about_ans and "70" in loc_ans,
      f"about={about_ans[:60]} | loc={loc_ans[:60]}")

price_ans = menu_search.format_answer(menu_search.lookup("بكام الزبادي اليوناني"))
summary_ans = menu_search.format_answer(menu_search.lookup("الحلويات"))
offers_ans = menu_search.offers_answer() or ""
check("ردود المنيو والعروض بتجاوب بالأسعار مباشرة بدون ملاحظات إضافية",
      "36 جنيه" in price_ans and "15446" not in price_ans and "15446" not in summary_ans and "15446" not in offers_ans,
      f"price={price_ans[-60:]} | summary={summary_ans[-60:]} | offers={offers_ans[-60:]}")

merged_kb = build_knowledge("بيانات حية من الموقع")
check("build_knowledge بيدمج معلومات الشركة مع كاش الموقع",
      all(w in merged_kb for w in ("70 فرع", "5%", "15446", "بيانات حية من الموقع")), merged_kb[:120])

with patch.dict(os.environ, {"WHATSAPP_APP_SECRET": ""}), patch.object(wa_channel, "WA_APP_SECRET", ""):
    check("واتساب signature_ok يرفض الطلب لما WHATSAPP_APP_SECRET فاضي",
          wa_channel.signature_ok(b"body", "") is False)

with patch.dict(os.environ, {"WHATSAPP_APP_SECRET": "wa-secret"}):
    valid_sig = "sha256=" + hmac.new(b"wa-secret", b"hello", hashlib.sha256).hexdigest()
    check("واتساب signature_ok يرفض التوقيع الغلط ويقبل الصحيح",
          wa_channel.signature_ok(b"hello", "sha256=bad") is False
          and wa_channel.signature_ok(b"hello", valid_sig) is True)

r_fail = MagicMock(ok=False, status_code=400, text='{"message":"Could not find the \'message_id\' column"}')
r_ok = MagicMock(ok=True, status_code=201, text="")
with patch.object(supabase_client, "is_enabled", return_value=True), \
        patch.object(supabase_client.requests, "post", side_effect=[r_fail, r_ok]) as mock_post:
    saved = supabase_client.insert_message("s1", "u1", "app", "user", "مرحبا", source="test", message_id="m123")
    check("Supabase insert_message بيعيد المحاولة بدون message_id لو العمود لسه ماتضافش",
          saved is True and mock_post.call_count == 2 and "message_id" not in mock_post.call_args_list[1].kwargs["json"],
          f"saved={saved} calls={mock_post.call_count}")

passed = sum(results)
print(f"\nالنتيجة: {passed} من {len(results)} نجحوا")

if "--live" in sys.argv:
    if not gemini_client.is_enabled():
        sys.exit("مفيش GEMINI_API_KEY في .env")
    print("\n=== محادثة حقيقية مع Gemini (راجع الردود بعينك) ===")
    if True:
        replies = []
        for q in ["عايز اعرف الفرق بين الفريش والمعلب", "وايه الأنسب للأطفال منهم؟", "ايه رأيك في الطقس النهاردة؟"]:
            reply, ok = answer(q, "chk:live")
            replies.append(reply)
            print(f"\nالعميل: {q}\nالبوت : {reply}")
    check("الرد التاني مابيبدأش بترحيب", "أهلاً" not in replies[1][:25] and "اهلا" not in replies[1][:25], replies[1][:60])
