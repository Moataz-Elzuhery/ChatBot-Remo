# فحص ذاتي: بيجرب أهم سلوكيات البوت ويقولك ✅ أو ❌.
#   python tools/self_check.py          فحص كامل (Gemini محاكى، مفيش استهلاك حصة)
#   python tools/self_check.py --live   كمان يجرب محادثة حقيقية مع Gemini (محتاج المفتاح)
# مابيلمسش قاعدة بياناتك ولا ملف الأسئلة: بيستخدم ملف مؤقت.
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
sample = "بالتأكيد يا فندم:\n• زبادي يوناني: 36 جنيه\n   تفاصيل طويلة جداً للمكونات\nالأسعار حسب المنيو الحالي وقد تتغير، وللتأكيد يمكن لحضرتك التواصل مع الخط الساخن 15446."
spoken = to_speech(sample)
check("الصوت: من غير نقط وسطور التفاصيل وملحوظة الأسعار", "•" not in spoken and "تفاصيل طويلة" not in spoken and "الأسعار حسب" not in spoken and "36 جنيه" in spoken, spoken)
phones = to_speech("كلم الخط الساخن 15446 أو 0122560550 أو remaslandeg.com أو Info@remaslandeg.com")
check("الصوت: الأرقام رقم رقم، والموقع والإيميل بيتقروا صح", "1 5 4 4 6" in phones and "موقع ريماس لاند" in phones and "@" not in phones, phones)
long_speech = to_speech(". ".join(["جملة رقم %d فيها كلام كتير" % i for i in range(60)]))
check("الصوت: الرد الطويل بيتقص ويقول إن التفاصيل مكتوبة", len(long_speech) < 520 and "مكتوبة" in long_speech, str(len(long_speech)))
check("/chat بيرجع reply و speech", set(client.post("/chat", json={"message": "ازاي اطلب", "user_id": "voice:2"}).get_json()) == {"reply", "speech"})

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

passed = sum(results)
print(f"\nالنتيجة: {passed} من {len(results)} نجحوا")
print("ملحوظة: البوت لسه مابيتعلمش من المحادثات (المراجعة والـ RAG في المرحلتين 2 و3).")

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
