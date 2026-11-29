import requests

from chatbot.config import WA_ACCESS_TOKEN, WA_API_VERSION, WA_PHONE_NUMBER_ID


def send_text(to: str, body: str) -> bool:
    """بيبعت رسالة نصية لرقم على واتساب. بيرجع True لو نجح."""
    if not (WA_ACCESS_TOKEN and WA_PHONE_NUMBER_ID):
        print("WhatsApp: التوكن أو Phone Number ID ناقص في .env")
        return False

    url = f"https://graph.facebook.com/{WA_API_VERSION}/{WA_PHONE_NUMBER_ID}/messages"
    try:
        res = requests.post(
            url,
            headers={"Authorization": f"Bearer {WA_ACCESS_TOKEN}"},
            json={
                "messaging_product": "whatsapp",
                "to": to,
                "type": "text",
                "text": {"body": body[:4000]},   
            },
            timeout=10,
        )
        if not res.ok:
            print("WhatsApp send error:", res.status_code, res.text[:300])
            return False
        return True
    except Exception as e:
        print("WhatsApp send error:", e)
        return False
