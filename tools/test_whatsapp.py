# بيفحص توكن واتساب ويقولك المشكلة فين (من غير ما يطبع التوكن).   python tools/test_whatsapp.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import requests

from chatbot.config import WA_ACCESS_TOKEN, WA_API_VERSION, WA_PHONE_NUMBER_ID

if not WA_ACCESS_TOKEN or not WA_PHONE_NUMBER_ID:
    sys.exit("WHATSAPP_ACCESS_TOKEN أو WHATSAPP_PHONE_NUMBER_ID ناقص في ملف .env")

print(f"طول التوكن: {len(WA_ACCESS_TOKEN)} حرف | الإصدار: {WA_API_VERSION} | Phone ID: {WA_PHONE_NUMBER_ID}")
if any(c in WA_ACCESS_TOKEN for c in " \"'\r\n"):
    print("⚠️ التوكن فيه مسافة أو علامة تنصيص. شيلها من .env (من غير مسافات ولا علامات حوالين =).")

try:
    res = requests.get(
        f"https://graph.facebook.com/{WA_API_VERSION}/{WA_PHONE_NUMBER_ID}",
        params={"fields": "display_phone_number,verified_name,quality_rating"},
        headers={"Authorization": f"Bearer {WA_ACCESS_TOKEN}"},
        timeout=15,
    )
except requests.RequestException as e:
    sys.exit(f"مقدرتش أوصل لـ graph.facebook.com: {e}\nافحص النت أو الـ firewall.")

data = res.json() if res.content else {}
if res.ok:
    print(f"✅ التوكن شغال. الرقم: {data.get('display_phone_number')} | الاسم: {data.get('verified_name')}")
    sys.exit(0)

error = data.get("error", {})
code, subcode = error.get("code"), error.get("error_subcode")
print(f"❌ الرد: {res.status_code} | code={code} subcode={subcode}\n   {error.get('message')}")

if code == 190:
    if subcode == 463:
        print("السبب: التوكن انتهت صلاحيته (التوكن التجريبي بينتهي بعد حوالي 24 ساعة).")
    else:
        print("السبب: التوكن غير صالح أو اتلغى (مثلاً لو غيرته أو ألغيته من Meta).")
    print("الحل: اعمل توكن جديد من System User في Meta Business Settings وحطه في .env.")
elif code == 100:
    print("السبب: WHATSAPP_PHONE_NUMBER_ID غلط، أو التوكن ملوش صلاحية على الرقم ده.")
elif code in (10, 200):
    print("السبب: التوكن ناقصه صلاحيات (محتاج whatsapp_business_messaging و whatsapp_business_management).")
