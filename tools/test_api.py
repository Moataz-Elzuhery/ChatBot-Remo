import os
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chatbot import config  # noqa: F401 - loads .env

if len(sys.argv) < 2:
    sys.exit('الاستخدام: python tools/test_api.py http://SERVER:5000 "سؤالك"')

base = sys.argv[1].rstrip("/")
question = " ".join(sys.argv[2:]) or "بكام الزبادي اليوناني"
api_key = os.getenv("APP_API_KEY", "").strip()
headers = {"X-API-Key": api_key} if api_key else {}

try:
    health = requests.get(base + "/health", timeout=10)
    print("health:", health.status_code, health.text.strip())
    res = requests.post(
        base + "/chat",
        json={"message": question, "user_id": "test-device"},
        headers=headers,
        timeout=30,
    )
    print("chat status:", res.status_code)
    print(res.json().get("reply", res.text))
except requests.RequestException as e:
    print("مقدرتش أوصل للسيرفر:", e)
    print("افحص: السيرفر شغال؟ الـ firewall؟ الرابط والبورت صح؟")
