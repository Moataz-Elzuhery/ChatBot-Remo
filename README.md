<div align="center">

# 🤖 RemasLand Chatbot — ريمو (Remo)

**المساعد الآلي الذكي لخدمة عملاء شركة ريماس لاند (RemasLand)**  
*ردود فورية على الأسعار والعروض • ذاكرة محادثة سياقية • تعلّم منضبط بالـ RAG • حماية إنتاجية • جاهز لأي قناة*

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.0-000000?style=for-the-badge&logo=flask&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![Gemini](https://img.shields.io/badge/AI-Gemini%20API-4285F4?style=for-the-badge&logo=google&logoColor=white)
![Tests](https://img.shields.io/badge/Self%20Check-89%2F89%20Passing-0E9F86?style=for-the-badge)
![Status](https://img.shields.io/badge/Status-Active%20Development-D9822B?style=for-the-badge)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue?style=for-the-badge)](LICENSE)

[التشغيل السريع](#التشغيل-خطوة-بخطوة) • [المعمارية](#المعمارية-وتدفق-الرسائل) • [الداشبورد والـ RAG](#لوحة-المتابعة-ونظام-التعلم-rag) • [الـ API والقنوات](#الربط-مع-القنوات-والـ-api) • [الإعدادات](#إعدادات-البيئة-env) • [قابلية التطوير](#قابلية-التطوير-والتوسع) • [حل المشاكل](#حلول-سريعة-لأشهر-المشاكل)

</div>

---

## 📑 فهرس المحتويات

1. [نظرة عامة وحالة المشروع](#نظرة-عامة-وحالة-المشروع)
2. [المعمارية وتدفق الرسائل](#المعمارية-وتدفق-الرسائل)
3. [التشغيل خطوة بخطوة (Docker / Python / الإنتاج)](#التشغيل-خطوة-بخطوة)
4. [فتح الشات بوت ولوحة المتابعة](#فتح-الشات-بوت-ولوحة-المتابعة)
5. [لوحة المتابعة ونظام التعلّم (RAG)](#لوحة-المتابعة-ونظام-التعلم-rag)
6. [الربط مع القنوات والـ API](#الربط-مع-القنوات-والـ-api)
7. [تحديث المنيو والأسعار (`menu.xlsx`)](#تحديث-المنيو-والأسعار)
8. [إعدادات البيئة (`.env`) والحماية](#إعدادات-البيئة-env)
9. [أدوات الفحص والتشخيص (`tools/`)](#أدوات-الفحص-والتشخيص)
10. [هيكل المشروع وربط الملفات](#هيكل-المشروع-وربط-الملفات)
11. [قابلية التطوير والتوسّع وخارطة الطريق](#قابلية-التطوير-والتوسع)
12. [حلول سريعة لأشهر المشاكل](#حلول-سريعة-لأشهر-المشاكل)

---

## نظرة عامة وحالة المشروع

**ريمو (Remo)** هو شات بوت خدمة عملاء لشركة **ريماس لاند** يتحدث باللهجة المصرية الرسمية المهذبة، ومصمم بمعمارية معيارية (Modular) تجمع بين **البحث المباشر في المنيو الرسمي**، و**الردود الجاهزة**، و**التعلّم المنضبط عبر RAG**، و**الذكاء الاصطناعي (Gemini)**، مع طبقات حماية جاهزة للإنتاج.

| المكوّن | الحالة | التفاصيل والرابط |
|---|:---:|---|
| المحادثة السياقية والذاكرة المستقلة لكل عميل | ✅ شغّال | يفهم المتابعات (*«وبكام ده؟»*) ولا يكرر الترحيب — [conversation.py](chatbot/services/conversation.py) |
| محرك البحث في المنيو والعروض (`menu.xlsx`) | ✅ شغّال | ~229 صنفاً، تصحيح إملائي، وتحديث فوري بدون Restart — [قسم المنيو](#تحديث-المنيو-والأسعار) |
| الردود الجاهزة + معرفة الموقع والمتجر | ✅ شغّال | 12 نية جاهزة + كاش تلقائي من الموقع وWooCommerce — [intents.py](chatbot/data/intents.py) |
| لوحة المراجعة والموافقة البشرية | ✅ شغّال | تجميع المتشابه، اقتراح Gemini كمسودة، واعتماد يدوي — [قسم الداشبورد](#لوحة-المتابعة-ونظام-التعلم-rag) |
| **التعلّم من الإجابات المعتمدة (RAG)** | ✅ شغّال | رد فوري من المعرفة المعتمدة + عدّاد `hits` + رفض الأسعار — [knowledge_base.py](chatbot/services/knowledge_base.py) |
| **النسخة الصوتية للردود (`speech`)** | ✅ شغّال | نص منظّف جاهز للقراءة الصوتية (TTS) مع كل رد — [speech.py](chatbot/services/speech.py) |
| **طبقات الحماية الإنتاجية** | ✅ شغّال | مفتاح `X-API-Key`، حد كلي وحد IP لـ Gemini، مسار داشبورد مخفي، قفل Brute-Force، وتقييد `CORS` — [قسم الإعدادات](#إعدادات-البيئة-env) |
| قناة واتساب (Meta Cloud API) | ✅ جاهزة | تُفعّل من `.env` مع تحقق توقيع `HMAC-SHA256` — [قسم واتساب](#3-قناة-واتساب-meta-cloud-api) |
| **التطويرات القادمة (Semantic RAG + لوحة متقدمة)** | 🚧 قيد التطوير | المشروع مصمّم للتوسّع المستمر — [خارطة الطريق](#قابلية-التطوير-والتوسع) |

> [!TIP]
> تم التحقق من جميع المكونات بـ **61 اختباراً تلقائياً** في [self_check.py](tools/self_check.py) وإثبات حي كامل للـ RAG على Docker في [prove_rag.py](tools/prove_rag.py).

---

## المعمارية وتدفق الرسائل

يعتمد البوت على **محرك قرار هجين من 6 خطوات** في [reply_engine.py](chatbot/services/reply_engine.py)، بحيث يرد بأسرع وأدق مصدر متاح قبل استهلاك حصة الذكاء الاصطناعي:

```mermaid
flowchart TD
    C1["🌐 ويدجت الموقع (Web)"] -->|POST /chat| R["routes.py<br/>فحص المفتاح / الدومين + IP"]
    C2["📱 أي تطبيق / عميل API"] -->|POST /chat + X-API-Key| R
    C3["💬 واتساب (Meta Cloud API)"] -->|POST /webhook + HMAC| WA["channels/whatsapp.py"]

    R --> RE["🧠 reply_engine.py (محرك القرار)"]
    WA --> RE
    RE <--> MEM["ذاكرة الجلسة<br/>conversation.py"]

    RE --> S1{"1) سعر صنف في المنيو؟"}
    S1 -->|نعم| A1["رد فوري من menu.xlsx<br/>(بدون Gemini)"]
    S1 -->|لا| S2{"2) إجابة معتمدة قوية (RAG)؟"}
    S2 -->|نعم| A2["رد فوري من kb_entries<br/>+ زيادة عدّاد hits"]
    S2 -->|لا| S3{"3) سؤال عام عن العروض؟"}
    S3 -->|نعم| A3["أكبر 4 عروض توفيراً"]
    S3 -->|لا| S4{"4) كلمة مفتاحية جاهزة؟"}
    S4 -->|نعم| A4["رد جاهز من 12 نية"]
    S4 -->|لا| RL{"5) فحص حدود Gemini<br/>(مستخدم + IP + حد كلي)"}

    RL -->|تجاوز الحد| A5["رسالة ضغط مؤقت / حد استخدام<br/>(بدون تسجيل في القاعدة)"]
    RL -->|مسموح| GEM["Gemini Client<br/>موديلات احتياطية + Cooldown"]

    WK["كاش الموقع + المنيو + RAG القريب"] --> GEM
    GEM -->|رد ناجح| A6["إرسال الرد + تسجيل للمراجعة فقط"]
    GEM -->|غير متأكد / عطل| UN["6) استيضاح ← الخط الساخن 15446<br/>+ تسجيل وتجميع في SQLite"]
```

---

## التشغيل خطوة بخطوة

### الخطوة 0 — تجهيز ملف `.env` (مرة واحدة)
انسخ نموذج الإعدادات [.env.example](.env.example) باسم `.env`، وحط على الأقل مفتاح Gemini وباسورد الداشبورد:

```powershell
copy .env.example .env
```

> [!IMPORTANT]
> الحد الأدنى للتشغيل: `GEMINI_API_KEY` و `DASHBOARD_PASSWORD`.  
> قبل النشر العام يُفضّل إضافة `APP_API_KEY` وتغيير `DASHBOARD_PATH` (انظر [جدول الإعدادات](#إعدادات-البيئة-env)).

---

### الطريقة أ: التشغيل بـ Docker (الأسهل والموصى بها)

**المتطلب:** تثبيت وتشغيل **Docker Desktop**.

1. **التشغيل السريع على Windows:** اضغط مرتين على [start.bat](start.bat) (بيجهّز فولدر `menu` ويبني ويشغّل الكونتينر تلقائياً).
2. **أو من التيرمينال (PowerShell / Bash):**
   ```powershell
   mkdir menu
   copy chatbot\data\menu.xlsx menu\menu.xlsx
   docker compose up -d --build
   ```

**الأوامر اللي هتحتاجها دايماً مع Docker:**
| عايز تعمل إيه؟ | الأمر |
|---|---|
| تطبيق تعديل جديد في ملف `.env` | `docker compose up -d --force-recreate` |
| تطبيق تعديل جديد في الكود | `docker compose up -d --build` |
| متابعة اللوج لحظياً | `docker compose logs -f chatbot` |
| إيقاف السيرفر | `docker compose down` |
| فحص قاعدة البيانات داخل الكونتينر | `docker exec remasland-chatbot python tools/show_db.py` |

---

### الطريقة ب: التشغيل المحلي بـ Python (للتطوير والتجربة السريعة)

**المتطلب:** **Python 3.10+** (ولو Docker شغّال، وقّفه الأول بـ `docker compose down` عشان بورت `5001` يفضى).

```powershell
python -m venv .venv
.venv\Scripts\activate                  # على Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

- لتشغيل وضع التطوير (إعادة تشغيل تلقائية عند تعديل الكود): `set FLASK_DEBUG=1` قبل `python run.py`.
- لرؤية المسار اللي رد على كل رسالة في التيرمينال (منيو / RAG / نية / Gemini): `set CHAT_DEBUG=1`.

---

### الطريقة ج: التشغيل الإنتاجي بدون Docker (Waitress)

على سيرفر الشركة (Windows Server أو Linux)، استخدم [wsgi.py](wsgi.py) مع Waitress بدل `run.py`:

```powershell
waitress-serve --listen=0.0.0.0:5001 --threads=16 wsgi:app
```

> [!WARNING]
> شغّل السيرفر دائماً كـ **Process واحد** (`--threads=16`) لأن الذاكرة وحدود الاستخدام والكاش محفوظة في الـ RAM.  
> لدليل النشر الكامل (systemd، NSSM، HTTPS، وCloudflare Tunnel) راجع **[DEPLOY.md](DEPLOY.md)**.

---

## فتح الشات بوت ولوحة المتابعة

بعد التشغيل، افتح المتصفح وجرّب الروابط دي فوراً:

| الصفحة | الرابط | ملاحظات الفتح |
|---|---|---|
| **تجربة الشات (الويدجت)** | `http://localhost:5001/` | اضغط على أيقونة الشات 💬 أسفل اليسار وابدأ المحادثة |
| **فحص سلامة السيرفر** | `http://localhost:5001/health` | لازم يرجّع `{"status":"ok"}` |
| **لوحة المتابعة الرئيسية** | `http://localhost:5001/dashboard` *(أو `DASHBOARD_PATH`)* | **اليوزر:** أي اسم (مثل `admin`) • **الباسورد:** `DASHBOARD_PASSWORD` |
| **مراجعة الأسئلة (RAG)** | `http://localhost:5001/<DASHBOARD_PATH>/questions` | مراجعة الأسئلة غير المجابة وردود Gemini واعتمادها |
| **المعرفة المعتمدة** | `http://localhost:5001/<DASHBOARD_PATH>/knowledge` | إدارة الإجابات المعتمدة ومتابعة عدّاد `hits` |

ولاختبار السيرفر من التيرمينال مباشرة:
```powershell
python tools/test_api.py http://localhost:5001 "بكام الزبادي اليوناني"
```

---

## لوحة المتابعة ونظام التعلّم (RAG)

تم بناء دورة تعلّم منضبطة بالكامل عبر [dashboard.py](chatbot/dashboard.py)، [admin.py](chatbot/admin.py)، [store.py](chatbot/services/store.py)، و[knowledge_base.py](chatbot/services/knowledge_base.py):

1. **الالتقاط والتجميع التلقائي:** أي سؤال البوت ماعرفش يجاوبه (أو رد عليه Gemini) بيتخزّن في SQLite (`logs/chatbot.db`) وبيتجمع تلقائياً مع الأسئلة المتشابهة في مجموعات (`clusters`).
2. **المراجعة والاعتماد البشري:** من شاشة `<DASHBOARD_PATH>/questions` يقدر المسؤول:
   - يضغط **«اقترح إجابة بـ Gemini»** ([suggester.py](chatbot/services/suggester.py)) لكتابة مسودة مبدئية.
   - يحفظها **كمسودة** أو يعدّلها أو يضغط **«تجاهل»**.
   - يضغط **«اعتماد»** ← بتنتقل فوراً لجدول المعرفة المعتمدة (`kb_entries`).
3. **الاستخدام الفوري في الردود (RAG):**
   - لو سؤال العميل الجديد مطابق بنسبة قوية (≥ 70%) لإجابة معتمدة ← البوت يرد بيها فوراً بدون Gemini ويزوّد عدّاد `hits`.
   - لو قريب منها (≥ 40%) ← بيبعتها لـ Gemini كمرجع موثوق يصيغ منه الرد.
   - أي تعديل أو تعطيل من `<DASHBOARD_PATH>/knowledge` بيسري **فوراً بدون Restart**.

> [!IMPORTANT]
> **قاعدتان أساسيتان في التعلّم:**
> 1. **لا تعلّم عشوائي:** البوت لا يحفظ ردود Gemini كمعرفة تلقائياً أبداً؛ الاعتماد بيد المسؤول فقط.
> 2. **الأسعار من المنيو فقط:** [kb_rules.py](chatbot/services/kb_rules.py) يرفض تلقائياً حفظ أي إجابة معتمدة تحتوي على سعر (مثل `75 جنيه`).

---

## الربط مع القنوات والـ API

### 1) نقطة الشات `POST /chat` (لأي تطبيق أو منصة)
- **الهيدرز:** `Content-Type: application/json` + `X-API-Key: <APP_API_KEY>` *(مطلوب لو `APP_API_KEY` متحدد في `.env`)*.
- **الطلب:**
  ```json
  {
    "message": "بكام الزبادي اليوناني",
    "user_id": "unique-user-or-device-id",
    "channel": "app"
  }
  ```
- **الرد (`200 OK`):**
  ```json
  {
    "reply": "بالتأكيد يا فندم:\n• زبادي يوناني: 36 جنيه ...",
    "speech": "بالتأكيد يا فندم. زبادي يوناني 36 جنيه."
  }
  ```
- يُفضّل ضبط `timeout` عند العميل على **25 ثانية** على الأقل (لأن Gemini في حالات التبديل بين الموديلات قد يستغرق حتى 16 ثانية).

### 2) ويدجت الموقع الإلكتروني (Web Widget)
- ملفات الويدجت: [chatbot.js](chatbot/static/chatbot.js) و[chatbot.css](chatbot/static/chatbot.css).
- يشتغل بدون مفتاح سري عند إرسال `channel: "web"` بشرط يكون الطلب من نفس السيرفر أو دومين مسجّل في `ALLOWED_ORIGINS`.
- لتخصيص الألوان والهوية: عدّل متغيرات `:root` في أول [chatbot.css](chatbot/static/chatbot.css).

### 3) قناة تطبيق Flutter وربط Supabase (Postgres Chat Memory & History)
قناة مخصصة في [flutter.py](chatbot/channels/flutter.py) تستخدم نفس المحرك الموحّد (`reply_engine.py`) ومحمية بـ `X-API-Key`:

| النقطة | الطريقة | الوظيفة |
|---|---|---|
| `/api/flutter/chat` | `POST` | يستقبل نص (JSON) أو **صوت (`audio`) أو صورة (`image`)** (`multipart/form-data` أو `base64`) ويرد **دائماً كنص** (`{reply, session_id, source, transcript?}`) ويحفظ المحادثة في Supabase |
| `/api/flutter/history?user_id=...&limit=30` | `GET` | يجلب تاريخ محادثات العميل من Supabase لعرضه في شاشة الشات |
| `/api/flutter/session/reset` | `POST` | يبدأ جلسة جديدة للعميل مع الاحتفاظ بالمحادثات القديمة في الـ History |

**لتفعيل Supabase (المنيو + الذاكرة الدائمة):**
1. شغّل [supabase_schema.sql](supabase_schema.sql) مرة واحدة في **SQL Editor** داخل مشروعك على Supabase (ينشئ `menu_items`، `chat_sessions`، و`chat_messages`).
2. أضف `SUPABASE_URL` و`SUPABASE_SERVICE_ROLE_KEY` في `.env`.
3. ارفع المنيو الحالي لـ Supabase بأمر واحد: `python tools/sync_menu_to_supabase.py` (ولو Supabase مش متفعل، البوت بيكمل تلقائياً من `menu.xlsx` والذاكرة المحلية).

### 4) قناة واتساب (Meta Cloud API)
الكود جاهز في [whatsapp.py](chatbot/channels/whatsapp.py) و[whatsapp_client.py](chatbot/services/whatsapp_client.py):
- فعّلها من `.env` عبر `WHATSAPP_ENABLED=true` ومعاها: `WHATSAPP_ACCESS_TOKEN`، `WHATSAPP_PHONE_NUMBER_ID`، `WHATSAPP_VERIFY_TOKEN`، و`WHATSAPP_APP_SECRET`.
- في Meta for Developers اربط Webhook Callback URL بـ `https://الدومين/webhook`.

---

## تحديث المنيو والأسعار

- الشيت المقروء في [menu.xlsx](chatbot/data/menu.xlsx): **«قاعدة البيانات الموحدة»** (صف 1 عنوان، صف 2 أعمدة، والعمود الأخير الحالة `متاح` أو `نشط`).
- **تحديث الأسعار بدون Restart ولا Rebuild:**
  - **مع Docker:** استبدل `menu/menu.xlsx` فقط.
  - **بدون Docker:** استبدل `chatbot/data/menu.xlsx` فقط.
  - [menu_search.py](chatbot/services/menu_search.py) يراقب وقت تعديل الملف ويعيد الفهرسة تلقائياً.

---

## إعدادات البيئة (`.env`)

<details open>
<summary><strong>عرض جدول جميع متغيرات `.env` (الذكاء الاصطناعي • الحماية • الداشبورد • القنوات)</strong></summary>

| القسم | المتغير | الافتراضي | الوصف |
|---|---|---|---|
| **Gemini** | `GEMINI_API_KEY` | *(مطلوب)* | مفتاح Gemini API |
| | `GEMINI_MODEL` | `gemini-flash-lite-latest` | الموديل الأساسي |
| | `GEMINI_FALLBACK_MODELS` | `gemini-3.5-flash,...` | موديلات احتياطية تتجرب تلقائياً عند العطل |
| | `GEMINI_TIMEOUT` | `8` | مهلة الانتظار بالثواني لكل موديل |
| **حدود الاستخدام** | `GEMINI_LIMIT_PER_HOUR` | `20` | الحد لكل مستخدم في الساعة |
| | `GEMINI_LIMIT_PER_IP_HOUR` | `60` | الحد لكل IP في الساعة (يمنع التحايل بتغيير `user_id`) |
| | `GEMINI_GLOBAL_LIMIT_PER_HOUR` | `300` | الحد الكلي للسيرفر كله في الساعة |
| | `GEMINI_GLOBAL_LIMIT_PER_DAY` | `2000` | الحد الكلي للسيرفر كله في اليوم |
| **الحماية** | `APP_API_KEY` | *(فاضي)* | مفتاح سري لـ `/chat` عبر `X-API-Key` (مفتوح للتطوير لو فاضي) |
| | `ALLOWED_ORIGINS` | `https://remaslandeg.com,...` | الدومينات المسموحة لويدجت الموقع و`CORS` |
| | `TRUST_PROXY` | `false` | خلّيها `true` فقط ورا Cloudflare Tunnel أو nginx |
| **الداشبورد** | `DASHBOARD_PASSWORD` | *(مطلوب)* | باسورد الداشبورد (لو فاضي يرجّع `404`) |
| | `DASHBOARD_PATH` | `/dashboard` | مسار مخفي للداشبورد مثل `/rl-admin-8f3k` |
| | `DASHBOARD_MAX_ATTEMPTS` | `5` | محاولات الدخول الخاطئة قبل قفل الـ IP |
| | `DASHBOARD_LOCKOUT_SECONDS` | `900` | مدة قفل الـ IP بالثواني (15 دقيقة) |
| **الموقع والمنيو** | `WEBSITE_BASE_URL` | `https://remaslandeg.com` | موقع الشركة لسحب المعلومات والمنتجات |
| | `WEBSITE_CACHE_HOURS` | `6` | مدة تحديث كاش الموقع بالساعات |
| | `MENU_FILE` | `chatbot/data/menu.xlsx` | مسار بديل لملف المنيو (يستخدمه Docker) |
| | `LOG_UNANSWERED` | `true` | تسجيل الأسئلة غير المجابة وردود Gemini |
| **التواصل وواتساب** | `HOTLINE` · `SUPPORT_PHONE` · `SUPPORT_EMAIL` | `15446` · `0122560550` · `Info@remaslandeg.com` | بيانات التواصل داخل ردود البوت |
| | `WHATSAPP_*` | — | إعدادات ربط Meta Cloud API (راجع [.env.example](.env.example)) |

</details>

---

## أدوات الفحص والتشخيص

| الأداة | الأمر | الوظيفة |
|---|---|---|
| [self_check.py](tools/self_check.py) | `python tools/self_check.py` | 61 اختباراً شاملاً (ذاكرة، منيو، RAG، حماية، صوت) بدون استهلاك حصة |
| [self_check.py](tools/self_check.py) | `python tools/self_check.py --live` | نفس الاختبارات + محادثة حقيقية مع Gemini |
| [prove_rag.py](tools/prove_rag.py) | `python tools/prove_rag.py` | إثبات دورة الـ RAG كاملة (معزول) |
| [prove_rag.py](tools/prove_rag.py) | `python tools/prove_rag.py --live http://localhost:5001` | إثبات حي على السيرفر الشغال وتنظيف تلقائي |
| [show_db.py](tools/show_db.py) | `python tools/show_db.py` | عرض الأسئلة المسجلة، المعرفة المعتمدة، وعدّاد `hits` |
| [chat_cli.py](tools/chat_cli.py) | `python tools/chat_cli.py` | محادثة تفاعلية بذاكرة من التيرمينال |
| [test_api.py](tools/test_api.py) | `python tools/test_api.py http://localhost:5001 "سؤالك"` | اختبار `/health` و`/chat` (يقرأ `APP_API_KEY` تلقائياً) |
| [test_menu.py](tools/test_menu.py) | `python tools/test_menu.py "بكام الزبادي"` | فحص البحث والدرجات في المنيو |
| [test_gemini.py](tools/test_gemini.py) | `python tools/test_gemini.py` | اختبار مفتاح Gemini واقتراح أسرع الموديلات الشغالة |
| [show_website_knowledge.py](tools/show_website_knowledge.py) | `python tools/show_website_knowledge.py` | تحديث وعرض النص المسحوب من الموقع والمتجر |

> **مع Docker:** شغّل أي أداة جوه الكونتينر عبر `docker exec remasland-chatbot python tools/<script>.py`.

---

## هيكل المشروع وربط الملفات

```text
remasland-chatbot/
├── run.py · wsgi.py                      نقاط التشغيل (محلي / إنتاج Waitress)
├── Dockerfile · docker-compose.yml       حاوية الإنتاج وربط المنيو والسجلات
├── start.bat                             تشغيل سريع بضغطة واحدة على Windows
├── .env.example · DEPLOY.md              نموذج الإعدادات ودليل النشر للـ IT
├── menu/menu.xlsx                        المنيو الخارجي لـ Docker (تحديث بدون Rebuild)
├── chatbot/
│   ├── __init__.py · config.py           بناء التطبيق، CORS، الحماية، والإعدادات
│   ├── routes.py                         /  و  /chat  و  /health
│   ├── dashboard.py · admin.py           لوحة المتابعة + مراجعة الأسئلة + إدارة المعرفة
│   ├── channels/whatsapp.py              قناة واتساب (Meta Cloud API)
│   ├── data/                             menu.xlsx · intents.py · messages.py · company_info.py
│   ├── services/                         reply_engine · menu_search · knowledge_base · kb_rules
│   │                                     store · suggester · gemini_client · website_knowledge
│   │                                     conversation · rate_limiter · speech · text_utils
│   ├── static/                           chatbot.js/css · dashboard.js/css · admin.js
│   └── templates/                        index.html · dashboard.html · admin_*.html
├── tools/                                أدوات الفحص والاختبار والإثبات
└── logs/                                 تتولّد تلقائياً: chatbot.db · website_cache.json
```

---

## قابلية التطوير والتوسّع

المشروع مبني بمبدأ **فصل المسؤوليات (Separation of Concerns)** — كل قناة، وكل مصدر معرفة، وكل مزوّد ذكاء اصطناعي في ملف مستقل، مما يجعله قابلاً للتطوير المستمر دون كسر الأجزاء الشغالة:

### كيف تضيف ميزة جديدة بسهولة؟

| التطوير المطلوب | المكان وطريقة التوسّع |
|---|---|
| **إضافة قناة جديدة** (Telegram، Messenger، Instagram...) | أنشئ Blueprint جديد داخل `chatbot/channels/` ينادي `reply_engine.answer(text, "<channel>:" + sender)` وسجّله في [chatbot/__init__.py](chatbot/__init__.py). |
| **إضافة ردود جاهزة أو نوايا جديدة** | أضف عنصراً جديداً في [chatbot/data/intents.py](chatbot/data/intents.py) أو اعتمدها مباشرة من الداشبورد بدون كود. |
| **تطوير محرك الـ RAG إلى البحث الدلالي (Embeddings / Vector DB)** | طوّر دالة `search()` في [knowledge_base.py](chatbot/services/knowledge_base.py) فقط مع الإبقاء على نفس الواجهة (`KbMatch`) بدون تعديل `reply_engine.py`. |
| **تبديل أو إضافة مزوّد ذكاء اصطناعي آخر** | عدّل [gemini_client.py](chatbot/services/gemini_client.py) فقط (يستخدم صيغة OpenAI-compatible القياسية). |
| **تفعيل ذاكرة محادثات دائمة بعد إعادة التشغيل** | يوجد أساس جاهز في [conversation_memory.py](chatbot/services/conversation_memory.py) يمكن ربطه بـ [conversation.py](chatbot/services/conversation.py). |
| **تعديل أسلوب البوت أو رسائله الثابتة** | عدّل [company_info.py](chatbot/data/company_info.py) و[messages.py](chatbot/data/messages.py). |

### خارطة الطريق (Roadmap — التطويرات القادمة)

- [x] **المرحلة 1:** النواة الأساسية (ذاكرة سياقية، منيو وعروض، 12 نية، Gemini مع موديلات احتياطية، تسجيل وتجميع).
- [x] **المرحلة 2:** لوحة المراجعة والموافقة البشرية + اقتراحات Gemini + إدارة المعرفة.
- [x] **المرحلة 3:** التعلّم المنضبط بـ RAG (`knowledge_base.py`) + طابور مراجعة ردود Gemini + النسخة الصوتية (`speech`).
- [x] **المرحلة 4:** طبقات الحماية الإنتاجية (مفتاح API، حد كلي وحد IP لـ Gemini، إخفاء وقفل الداشبورد، تقييد CORS).
- [ ] **المرحلة 5 (قادم):** ترقية الـ RAG للبحث الدلالي (Embeddings) لفهم المرادفات والصياغات العامية الأوسع.
- [ ] **المرحلة 6 (قادم):** داشبورد متقدمة (إدارة المنيو من الواجهة، تعدد حسابات المشرفين، تقارير أداء تفصيلية، تقييم الردود 👍/👎، والاستعلام عن أقرب فرع).

---

## حلول سريعة لأشهر المشاكل

<details>
<summary><strong>اضغط لعرض الحلول السريعة (404 / 429 / 401 / بورت 5001 / تحديث .env)</strong></summary>

| المشكلة | السبب والحل |
|---|---|
| **الداشبورد بيرجع `404`** | إما `DASHBOARD_PASSWORD` فاضي في `.env`، أو فتحت `/dashboard` وأنت مغيّر `DASHBOARD_PATH`، أو عدّلت `.env` ونسيت تعمل `docker compose up -d --force-recreate`. |
| **الداشبورد بيرجع `429`** | تم إدخال الباسورد خطأ 5 مرات من نفس الـ IP — يُفك القفل تلقائياً بعد 15 دقيقة (أو بإعادة تشغيل السيرفر). |
| **`/chat` بيرجع `401`** | `APP_API_KEY` متفعل في `.env` والطلب بدون هيدر `X-API-Key` الصحيح (أو ويدجت من دومين غير مضاف في `ALLOWED_ORIGINS`). |
| **بورت `5001` مشغول عند تشغيل `run.py`** | كونتينر Docker شغّال وماسك البورت — وقّفه الأول بـ `docker compose down`. |
| **تعديل `.env` لم يُطبّق في Docker** | Docker يقرأ `.env` عند إنشاء الكونتينر — شغّل `docker compose up -d --force-recreate`. |

</details>

---

## الترخيص (License)

هذا المشروع مرخّص تحت رخصة **[Apache License 2.0](LICENSE)** — راجع ملف **[NOTICE](NOTICE)** لتفاصيل حقوق الملكية واستثناء العلامات التجارية.

---

<div align="center">

**إعداد وتطوير: المهندس معتز الزهيري**  
*مشروع شات بوت ريماس لاند (ريمو — Remo Chatbot) • قابل للتطوير والتوسّع المستمر*

[↑ العودة للأعلى](#-remasland-chatbot--ريمو-remo)

</div>
