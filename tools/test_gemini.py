# بيجرب كل موديلات فلاش النصية المتاحة لمفتاحك ويقولك أنهي شغال دلوقتي.
# التشغيل:  python tools/test_gemini.py
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import requests

from chatbot.config import GEMINI_API_KEY, GEMINI_MODELS, GEMINI_URL

# موديلات مش بتناسب الشات (صوت وصور وغيره)
SKIP = ("tts", "image", "live", "audio", "omni", "embedding")

HINTS = {
    400: "الطلب غلط أو اسم الموديل غلط",
    401: "المفتاح غلط أو منتهي",
    403: "المفتاح مش مصرح له",
    404: "الموديل مش موجود",
    429: "الحصة المجانية للموديل ده خلصت",
    503: "ضغط مؤقت عند جوجل (جرب بعد شوية)",
}

if not GEMINI_API_KEY:
    sys.exit("مفيش GEMINI_API_KEY في ملف .env")
headers = {"Authorization": f"Bearer {GEMINI_API_KEY}"}

# 1) الموديلات المتاحة لمفتاحك
try:
    res = requests.get(GEMINI_URL.replace("/chat/completions", "/models"), headers=headers, timeout=15)
    res.raise_for_status()
    names = [m["id"].replace("models/", "") for m in res.json().get("data", [])]
    candidates = [n for n in names if "flash" in n and not any(s in n for s in SKIP)]
except Exception as e:
    print("مقدرتش أجيب قايمة الموديلات:", e, "\nهجرب الموديلات اللي في الإعدادات.")
    candidates = list(GEMINI_MODELS)
print(f"هجرب {len(candidates)} موديل:\n")

# 2) تجربة كل موديل بطلب صغير
working = []
for model in candidates:
    start = time.time()
    try:
        res = requests.post(GEMINI_URL, headers=headers, timeout=30, json={
            "model": model, "max_tokens": 200, "reasoning_effort": "low",
            "messages": [{"role": "user", "content": "قول مرحبا في كلمة واحدة"}],
        })
        seconds = time.time() - start
        if res.ok:
            print(f"✅ {model:<40} {seconds:4.1f} ثانية")
            working.append(model)
        else:
            print(f"❌ {model:<40} {res.status_code} {HINTS.get(res.status_code, '')}")
    except Exception as e:
        print(f"❌ {model:<40} {e}")
    time.sleep(1)

# 3) التوصية: الموديلات الثابتة الأول (من غير preview)
stable = [m for m in working if "preview" not in m] or working
print()
if not stable:
    print("ولا موديل اشتغل دلوقتي. لو الأكواد 503 استنى 10 دقايق وجرب تاني، ولو 429 الحصة خلصت لحد بكرة.")
else:
    print("ضيف ده في ملف .env:\n")
    print(f"GEMINI_MODEL={stable[0]}")
    if len(stable) > 1:
        print("GEMINI_FALLBACK_MODELS=" + ",".join(stable[1:5]))
