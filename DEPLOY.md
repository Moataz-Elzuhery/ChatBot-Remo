# تشغيل شات بوت ريماس لاند على سيرفر الشركة

## المتطلبات
- Python 3.10 أو أحدث
- السيرفر يوصل للإنترنت (خروج) على دومينين:
  - generativelanguage.googleapis.com   (Gemini)
  - remaslandeg.com                     (معلومات الموقع)

## التركيب
1. انسخ فولدر المشروع على السيرفر.
2. أنشئ بيئة وثبّت المكتبات:
   - Windows:  python -m venv .venv  ثم  .venv\Scripts\activate  ثم  pip install -r requirements.txt
   - Linux:    python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
3. أنشئ ملف `.env` على السيرفر (من `.env.example`) وحط فيه GEMINI_API_KEY وباقي الإعدادات.
   مفيش حاجة خاصة بواتساب مطلوبة. لا ينسخ الملف من جهاز تاني بالإيميل.
4. شغّل:
   waitress-serve --listen=0.0.0.0:5001 --threads=16 wsgi:app
5. اختبر من جهاز تاني:  python tools/test_api.py http://SERVER:5001

مهم: شغّله كـ process واحد (مش عدة workers)، لأن حد الاستخدام والكاش بيتحفظوا في الذاكرة.

## التشغيل الدايم (يشتغل بعد إعادة تشغيل السيرفر)
- Windows: سجله كـ Service بأداة NSSM، أو Task Scheduler (At startup).
- Linux (systemd)، مثال لملف /etc/systemd/system/remasbot.service:

    [Unit]
    Description=RemasLand Chatbot
    After=network.target

    [Service]
    WorkingDirectory=/opt/remasland-chatbot
    ExecStart=/opt/remasland-chatbot/.venv/bin/waitress-serve --listen=127.0.0.1:5001 wsgi:app
    Restart=always

    [Install]
    WantedBy=multi-user.target

## الشبكة (لازم قسم الـ IT)
1. **التطبيق على موبايلات العملاء من برا الشركة**، فلازم الـ API يكون متاح من الإنترنت على رابط HTTPS
   (دومين + شهادة SSL). الطرق: reverse proxy (nginx / Caddy / IIS) مع فتح بورت 443،
   أو Cloudflare Tunnel (من غير فتح بورتات).
2. اسمح من برا بـ: /chat و /health بس (و /webhook لو واتساب متفعل).
3. امنع مسار الداشبورد (`DASHBOARD_PATH`، الافتراضي `/dashboard`) من الإنترنت، واسمح بيه من شبكة الشركة بس.
4. إعدادات الحماية الموصى بيها في `.env` قبل النشر:
   - `APP_API_KEY`: مفتاح سري يتبعت في هيدر `X-API-Key` للعملاء الخارجيين (ويدجت الموقع بيعدّي تلقائياً من الدومينات اللي في `ALLOWED_ORIGINS`).
   - `TRUST_PROXY=true`: لو السيرفر ورا Cloudflare Tunnel أو nginx (عشان ياخد IP العميل الحقيقي).
   - `DASHBOARD_PATH`: غيّره لمسار مخفي مثل `/rl-admin-8f3k` مع `DASHBOARD_PASSWORD` طويل وعشوائي.
   - حدود Gemini: `GEMINI_LIMIT_PER_HOUR` (للمستخدم)، `GEMINI_LIMIT_PER_IP_HOUR` (للـ IP)، و`GEMINI_GLOBAL_LIMIT_PER_HOUR` / `GEMINI_GLOBAL_LIMIT_PER_DAY` (للسيرفر كله).

## بعد التشغيل
- النسخ الاحتياطي: فولدر logs/ وملف .env.
- لو غيرت أسعار المنيو: استبدل chatbot/data/menu.xlsx (من غير restart).

## بديل: التشغيل بـ Docker (لو السيرفر Linux أو الـ IT بيستخدم Docker)
1. انسخ فولدر المشروع على السيرفر، وأنشئ `.env` (من `.env.example`).
2. حط ملف المنيو برا الصورة:   mkdir menu && cp chatbot/data/menu.xlsx menu/
3. شغّل:   docker compose up -d --build
4. اختبر:  python tools/test_api.py http://localhost:5001   (أو افتح /health)
- اللوج:        docker compose logs -f chatbot
- تحديث الكود:  docker compose up -d --build
- تحديث الأسعار: استبدل menu/menu.xlsx (من غير rebuild ولا restart)
- نسخة احتياطية للسجل:  docker compose cp chatbot:/app/logs ./logs-backup
- لو الإعدادات في .env طلعت غريبة (CRLF من Windows):  dos2unix .env

## Docker على Windows (أي جهاز)
المطلوب مرة واحدة: تثبيت Docker Desktop (Windows 10/11، ويحتاج WSL2).
1. افتح فولدر المشروع، وانسخ `.env.example` باسم `.env` وحط فيه GEMINI_API_KEY وباقي الإعدادات.
2. دوس مرتين على `start.bat` (بيجهز فولدر menu ويشغل `docker compose up -d --build`).
   أو من PowerShell جوه الفولدر:
       mkdir menu
       copy chatbot\data\menu.xlsx menu\menu.xlsx
       docker compose up -d --build
3. اختبر:  http://localhost:5001/health   أو   python tools/test_api.py http://localhost:5001
4. إيقاف:  docker compose down
- ملحوظة: Docker Desktop مش مدعوم رسمياً على Windows Server، وممكن يحتاج اشتراك للشركات الكبيرة.
  على السيرفر نفسه الأبسط تشغيل waitress كـ Service (الجزء الأول من الملف ده)، وDocker للأجهزة التانية.

## التطبيق للعملاء (الـ API عام)
- لازم رابط HTTPS عام. الأسهل على سيرفر Windows داخلي: Cloudflare Tunnel (بدون فتح بورتات).
- الـ IT يسمح من برا بـ /chat و /health بس، ويمنع /dashboard.

## واتساب (اختياري، مقفول افتراضياً)
التفعيل:
1. في `.env` حط `WHATSAPP_ENABLED=true` ومعاها `WHATSAPP_ACCESS_TOKEN` و`WHATSAPP_PHONE_NUMBER_ID` و`WHATSAPP_VERIFY_TOKEN` و`WHATSAPP_APP_SECRET` (شوف `.env.example`).
2. أعد تشغيل السيرفر. لازم يظهر في اللوج: `[whatsapp] القناة شغالة على /webhook`.
3. في Meta for Developers: Webhook Callback URL = `https://الدومين/webhook` والـ Verify token نفس `WHATSAPP_VERIFY_TOKEN`.
الشبكة: خروج لـ graph.facebook.com، ودخول من الإنترنت على /webhook عبر HTTPS (نفس رابط الـ API العام).
أمان: لا تفعّله من غير `WHATSAPP_APP_SECRET`، وإلا أي حد يقدر يبعت طلبات مزيفة للـ webhook.
رقم الدعم: لو حطيت `WHATSAPP_NUMBER` بيظهر لينك واتساب في رسالة الاعتذار ورد "التواصل".
