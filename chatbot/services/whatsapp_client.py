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


def download_media(media_id: str, max_bytes: int = 5 * 1024 * 1024):
    """بيحمّل ملف صوت أو صورة من Meta Cloud API. بيرجع (البايتس أو None، mime_type)."""
    if not (WA_ACCESS_TOKEN and media_id):
        return None, ""
    headers = {"Authorization": f"Bearer {WA_ACCESS_TOKEN}"}
    try:
        meta = requests.get(f"https://graph.facebook.com/{WA_API_VERSION}/{media_id}", headers=headers, timeout=10)
        if not meta.ok:
            print("WhatsApp media meta error:", meta.status_code, meta.text[:200])
            return None, ""
        info = meta.json()
        media_url = info.get("url", "")
        mime_type = info.get("mime_type", "")
        if not media_url:
            return None, ""
        res = requests.get(media_url, headers=headers, timeout=15, stream=True)
        if not res.ok:
            print("WhatsApp media download error:", res.status_code)
            return None, ""
        chunks, total = [], 0
        for chunk in res.iter_content(chunk_size=65536):
            total += len(chunk)
            if total > max_bytes + 1:
                chunks.append(chunk)
                break
            chunks.append(chunk)
        return b"".join(chunks), mime_type
    except Exception as e:
        print("WhatsApp media download error:", e)
        return None, ""
