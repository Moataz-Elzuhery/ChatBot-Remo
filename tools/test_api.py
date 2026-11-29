# بيجرب الـ API من أي جهاز على الشبكة (أو من برا).
# التشغيل:  python tools/test_api.py http://SERVER:5000 "بكام الزبادي اليوناني"
import sys

import requests

if len(sys.argv) < 2:
    sys.exit('الاستخدام: python tools/test_api.py http://SERVER:5000 "سؤالك"')

base = sys.argv[1].rstrip("/")
question = " ".join(sys.argv[2:]) or "بكام الزبادي اليوناني"

try:
    health = requests.get(base + "/health", timeout=10)
    print("health:", health.status_code, health.text.strip())
    res = requests.post(base + "/chat", json={"message": question, "user_id": "test-device"}, timeout=30)
    print("chat status:", res.status_code)
    print(res.json()["reply"])
except requests.RequestException as e:
    print("مقدرتش أوصل للسيرفر:", e)
    print("افحص: السيرفر شغال؟ الـ firewall؟ الرابط والبورت صح؟")
