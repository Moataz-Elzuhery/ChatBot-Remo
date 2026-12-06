# إثبات إن البوت بيخزن ويتعلم (RAG) وإن كل حاجة شغالة، بخطوات ودلائل من قاعدة البيانات نفسها.
#
#   python tools/prove_rag.py
#       تجربة آمنة ومعزولة: قاعدة بيانات مؤقتة وGemini محاكى. مابتلمسش بياناتك.
#
#   python tools/prove_rag.py --live http://localhost:5000
#       على السيرفر الشغال وقاعدتك الحقيقية (شغّل السيرفر الأول، ومن نفس فولدر المشروع).
#       بيسجل بيانات تجربة بكلمة مميزة وبينضفها في الآخر.
import os
import random
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chatbot.services import store

LIVE = "--live" in sys.argv
MARKER = f"تجربة{random.randint(1000, 9999)}"            # كلمة مميزة علشان بياناتنا ماتتلخبطش مع الحقيقية
USER = f"app:proof-{MARKER}"
QUESTIONS = [
    f"هل بتقبلوا استرجاع الطلبات التالفة {MARKER}",
    f"استرجاع الطلبات التالفة {MARKER} بتقبلوه",
    f"بتقبلوا استرجاع الطلبات التالفة {MARKER}",
]
LEARNED_Q = f"استرجاع الطلبات التالفة {MARKER}"            # صياغة جديدة ماسألناهاش قبل كده
ANSWER_1 = f"[{MARKER}] دي إجابة تجريبية معتمدة للاختبار فقط."
ANSWER_2 = f"[{MARKER}] دي النسخة بعد التعديل."


# ---------------- الاتصال بالبوت: محاكاة معزولة أو السيرفر الحقيقي ----------------
class Offline:
    name = "تجربة معزولة (قاعدة مؤقتة + Gemini محاكى)"

    def __init__(self):
        store.DB_FILE = Path(tempfile.mkdtemp()) / "proof.db"
        os.environ["DASHBOARD_PASSWORD"] = "proof-pass"
        from chatbot.services import gemini_client, rate_limiter, website_knowledge
        self.gemini_calls = []

        def fake_ask(message, menu_context="", history=None, first_message=True):
            self.gemini_calls.append(message)
            return None, "unsure"          # Gemini مش عارف يجاوب على السؤال التجريبي

        self._patches = [
            patch.object(website_knowledge, "start_background_refresh"),
            patch.object(gemini_client, "is_enabled", return_value=True),
            patch.object(gemini_client, "ask", side_effect=fake_ask),
            patch.object(rate_limiter, "allow", return_value=True),
        ]
        for p in self._patches:
            p.start()
        from chatbot import create_app, get_dashboard_path
        self.client = create_app().test_client()
        self.dash = get_dashboard_path()
        import base64
        self.auth = {"Authorization": "Basic " + base64.b64encode(b"x:proof-pass").decode()}
        api_key = os.getenv("APP_API_KEY", "").strip()
        self.chat_headers = {"X-API-Key": api_key} if api_key else {}

    def chat(self, message):
        return self.client.post("/chat", json={"message": message, "user_id": USER}, headers=self.chat_headers).get_json()["reply"]

    def post(self, path, **data):
        return self.client.post(path, data=data, headers=self.auth).status_code

    def stop(self):
        for p in self._patches:
            p.stop()


class Live:
    def __init__(self, base):
        import requests
        self.requests, self.base = requests, base.rstrip("/")
        self.name = f"السيرفر الشغال {self.base} وقاعدتك الحقيقية"
        password = os.getenv("DASHBOARD_PASSWORD", "")
        if not password:
            sys.exit("DASHBOARD_PASSWORD مش موجود في .env")
        from chatbot import get_dashboard_path
        self.dash = get_dashboard_path()
        api_key = os.getenv("APP_API_KEY", "").strip()
        self.chat_headers = {"X-API-Key": api_key} if api_key else {}
        self.auth = ("admin", password)
        self.gemini_calls = None
        try:
            health = requests.get(self.base + "/health", timeout=10)
            assert health.ok
        except Exception as e:
            sys.exit(f"السيرفر مش شغال على {self.base}: {e}")

    def chat(self, message):
        r = self.requests.post(
            self.base + "/chat",
            json={"message": message, "user_id": USER},
            headers=self.chat_headers,
            timeout=60,
        )
        return r.json()["reply"]

    def post(self, path, **data):
        return self.requests.post(self.base + path, data=data, auth=self.auth, allow_redirects=False, timeout=20).status_code

    def stop(self):
        pass


# ---------------- أدلة من قاعدة البيانات ----------------
def clusters():
    with closing(store.connect()) as db:
        return [dict(r) for r in db.execute(
            "SELECT id, label, count, status, kind, sample_answer FROM clusters WHERE label LIKE ? ORDER BY count DESC",
            (f"%{MARKER}%",))]


def kb_rows():
    with closing(store.connect()) as db:
        return [dict(r) for r in db.execute(
            "SELECT id, question, answer, hits, active FROM kb_entries WHERE question LIKE ? OR answer LIKE ?",
            (f"%{MARKER}%", f"%{MARKER}%"))]


def cleanup():
    with closing(store.connect()) as db:
        ids = [r["id"] for r in db.execute("SELECT id FROM clusters WHERE label LIKE ?", (f"%{MARKER}%",))]
        for cid in ids:
            db.execute("DELETE FROM questions WHERE cluster_id = ?", (cid,))
            db.execute("DELETE FROM drafts WHERE cluster_id = ?", (cid,))
            db.execute("DELETE FROM clusters WHERE id = ?", (cid,))
        db.execute("DELETE FROM kb_entries WHERE question LIKE ? OR answer LIKE ?", (f"%{MARKER}%", f"%{MARKER}%"))
        db.commit()


results = []


def check(ok, text, detail=""):
    results.append(ok)
    print(("   ✅ " if ok else "   ❌ ") + text + (f"\n        {detail}" if detail else ""))


def step(title):
    print(f"\n━━ {title}")


# ---------------- التجربة ----------------
def main():
    bot = Live(sys.argv[sys.argv.index("--live") + 1]) if LIVE else Offline()
    from chatbot.admin import csrf_token
    token = csrf_token()
    print(f"البيئة: {bot.name}\nقاعدة البيانات: {store.DB_FILE}\nالكلمة المميزة للتجربة: {MARKER}")

    try:
        step("1) نسأل البوت 3 مرات سؤال ملوش إجابة عنده (بصيغ مختلفة)")
        for q in QUESTIONS:
            print(f"   العميل: {q}\n   البوت : {bot.chat(q)[:90]}")

        step("2) دليل التخزين: هل السؤال اتسجل في قاعدة البيانات؟")
        found = clusters()
        total = sum(c["count"] for c in found)
        for c in found:
            print(f"   • مجموعة #{c['id']} | النوع: {c['kind']} | اتسألت {c['count']} مرة | الحالة: {c['status']}\n     \"{c['label']}\"")
        check(total >= 3, f"الأسئلة التلاتة اتخزنت في القاعدة (إجمالي {total})")
        check(len(found) <= 2, "الأسئلة المتشابهة اتجمعت في مجموعة (مش 3 صفوف منفصلة)", f"عدد المجموعات: {len(found)}")
        if not found:
            return
        target = found[0]

        step("3) المسؤول بيراجع ويعتمد إجابة (زي ما هيعمل من الداشبورد)")
        status = bot.post(f"{bot.dash}/questions/{target['id']}/approve", csrf=token, question=QUESTIONS[0],
                          variants="\n".join(QUESTIONS), answer=ANSWER_1)
        entries = kb_rows()
        check(status in (200, 303) and len(entries) == 1, "الإجابة المعتمدة اتخزنت في قاعدة المعرفة", f"HTTP {status} | {entries}")
        cluster_now = [c for c in clusters() if c["id"] == target["id"]]
        check(bool(cluster_now) and cluster_now[0]["status"] == "answered", "حالة المجموعة بقت (اتجاوبت)")
        if not entries:
            return
        kid = entries[0]["id"]

        step("4) البوت بيتعلم: نسأل بصياغة جديدة ماسألناهاش قبل كده")
        before = len(bot.gemini_calls) if bot.gemini_calls is not None else None
        reply = bot.chat(LEARNED_Q)
        print(f"   العميل: {LEARNED_Q}\n   البوت : {reply}")
        check(reply == ANSWER_1, "الرد هو الإجابة المعتمدة بالحرف")
        hits = kb_rows()[0]["hits"]
        check(hits >= 1, f"القاعدة سجلت إن الإجابة اتستخدمت ({hits} مرة)")
        if before is not None:
            check(len(bot.gemini_calls) == before, "Gemini ماتسألش خالص (الرد من المعرفة المعتمدة)")

        step("5) تعديل إجابة قديمة: البوت يستخدم النسخة الجديدة فوراً")
        bot.post(f"{bot.dash}/knowledge/{kid}/save", csrf=token, question=QUESTIONS[0], variants="\n".join(QUESTIONS), answer=ANSWER_2)
        reply = bot.chat(LEARNED_Q)
        print(f"   البوت بعد التعديل: {reply}")
        check(reply == ANSWER_2, "الرد اتغير للنسخة المعدلة بدون أي restart")

        step("6) قاعدة المنيو للأسعار: إجابة معتمدة فيها سعر بتترفض")
        bot.post(f"{bot.dash}/knowledge/{kid}/save", csrf=token, question=QUESTIONS[0], variants="", answer="سعره 75 جنيه")
        check(kb_rows()[0]["answer"] == ANSWER_2, "الإجابة اللي فيها سعر اترفضت والنسخة القديمة لسه موجودة")

        step("7) تعطيل الإجابة: البوت يبطل يستخدمها")
        bot.post(f"{bot.dash}/knowledge/{kid}/toggle", csrf=token)
        reply = bot.chat(LEARNED_Q)
        check(ANSWER_2 not in reply and ANSWER_1 not in reply, "بعد التعطيل البوت مابيردش بالإجابة")
    finally:
        step("تنظيف بيانات التجربة")
        cleanup()
        check(not clusters() and not kb_rows(), "اتمسحت بيانات التجربة من القاعدة")
        bot.stop()

    passed = sum(results)
    print(f"\nالنتيجة: {passed} من {len(results)} نجحوا")
    print("الإثبات:  السؤال اتخزن ← اتجمع ← المسؤول اعتمد ← البوت رد من المعرفة ← التعديل سرى فوراً ← التعطيل أوقفه."
          if passed == len(results) else "في خطوة فشلت: راجع الأسطر اللي عليها ❌.")


main()
