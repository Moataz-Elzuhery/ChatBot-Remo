import base64
import time

import requests

from chatbot.config import GEMINI_API_KEY, GEMINI_MODELS, GEMINI_TIMEOUT, GEMINI_URL
from chatbot.data.company_info import build_knowledge, build_system_prompt
from chatbot.services.website_knowledge import get_knowledge

# أكواد معناها "مشكلة مؤقتة عند جوجل أو الحصة خلصت": بنجرب موديل تاني
# (كل موديل ليه حصة مجانية لوحده، فالتنقل بينهم بيزود الحصة المتاحة)
RETRY_STATUS = {429, 500, 502, 503, 504}

_working_model = None  # آخر موديل اشتغل، علشان نبدأ بيه المرة الجاية

# الموديل اللي بيفشل بنسيبه يرتاح فترة، علشان كل عميل مايستناش نفس الفشل
REST_SECONDS = 60         # مشكلة مؤقتة (503 أو timeout)
REST_QUOTA_SECONDS = 300  # الحصة خلصت (429)
_rest_until = {}          # {اسم الموديل: الوقت اللي نرجع نجربه فيه}


def _rest(model, seconds):
    _rest_until[model] = time.monotonic() + seconds


def is_enabled() -> bool:
    return bool(GEMINI_API_KEY)


def _call(model, prompt, message, history):
    """بتبعت طلب لموديل واحد وبترجع الرد (requests.Response)."""
    return requests.post(
        GEMINI_URL,
        headers={"Authorization": f"Bearer {GEMINI_API_KEY}"},
        json={
            "model": model,
            "messages": [{"role": "system", "content": prompt}] + history
                        + [{"role": "user", "content": message}],
            "temperature": 0.3,
            "max_tokens": 1500,         # كبيرة علشان التفكير الداخلي مايخلصش الرد
            "reasoning_effort": "low",  # تفكير خفيف = أسرع وأرخص
        },
        timeout=GEMINI_TIMEOUT,
    )


def generate(system_prompt: str, message: str, history=None):
    """بتبعت لـ Gemini (بنفس منطق الموديلات الاحتياطية) وبترجع (النص، الحالة).
    الحالة: ok أو error."""
    global _working_model

    # بنبدأ بآخر موديل اشتغل، وبعدين الباقي بالترتيب
    models = ([_working_model] if _working_model else []) + \
             [m for m in GEMINI_MODELS if m != _working_model]

    # نتخطى الموديلات اللي لسه بترتاح (ولو كلهم بيرتاحوا نجرب برضه)
    now = time.monotonic()
    models = [m for m in models if _rest_until.get(m, 0) <= now] or models

    deadline = time.monotonic() + GEMINI_TIMEOUT * 2  # أقصى وقت كلي لكل المحاولات
    text = None

    for model in models:
        if time.monotonic() > deadline:
            print("Gemini: الوقت خلص قبل ما نجرب كل الموديلات")
            break

        try:
            res = _call(model, system_prompt, message, history or [])
        except requests.RequestException as e:
            print("Gemini error:", model, e)
            _rest(model, REST_SECONDS)
            continue

        if res.status_code in RETRY_STATUS:
            print("Gemini: مشكلة مؤقتة في", model, res.status_code, "- بنجرب اللي بعده")
            _rest(model, REST_QUOTA_SECONDS if res.status_code == 429 else REST_SECONDS)
            continue
        if res.status_code in (400, 404) and "model" in res.text.lower():
            print("Gemini: الموديل مش متاح:", model, res.text[:150])
            continue
        if not res.ok:
            print("Gemini error:", model, res.status_code, res.text[:300])
            return None, "error"  # مفتاح غلط وكده: مفيش فايدة نجرب غيره

        try:
            text = (res.json()["choices"][0]["message"]["content"] or "").strip()
        except (KeyError, IndexError, ValueError) as e:
            print("Gemini: رد غير متوقع:", e)
            continue
        _working_model = model
        _rest_until.pop(model, None)
        break

    if text is None:
        return None, "error"   # ولا موديل اشتغل
    return text, "ok"


def ask(message: str, menu_context: str = "", history=None, first_message: bool = True):
    """رد على عميل: بترجع (الرد، الحالة). الحالة: ok / unsure / error."""
    prompt = build_system_prompt(build_knowledge(get_knowledge()), menu_context, first_message)
    text, status = generate(prompt, message, history)
    if status != "ok":
        return None, "error"
    if not text or "[UNSURE]" in text:
        return None, "unsure"
    return text, "ok"


def generate_multimodal(prompt: str, data: bytes, mime_type: str):
    """بتبعت صورة أو صوت لـ Gemini (واجهة generateContent الأصلية) وترجع (النص، الحالة)."""
    global _working_model
    if not is_enabled():
        return None, "no_api_key"

    b64 = base64.b64encode(data).decode("ascii")
    payload = {
        "contents": [{
            "parts": [
                {"text": prompt},
                {"inlineData": {"mimeType": mime_type, "data": b64}},
            ]
        }],
        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 400},
    }

    models = ([_working_model] if _working_model else []) + [m for m in GEMINI_MODELS if m != _working_model]
    now = time.monotonic()
    models = [m for m in models if _rest_until.get(m, 0) <= now] or models
    deadline = time.monotonic() + GEMINI_TIMEOUT * 2

    for model in models:
        if time.monotonic() > deadline:
            break
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        try:
            res = requests.post(
                url,
                headers={"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"},
                json=payload,
                timeout=max(GEMINI_TIMEOUT, 15),
            )
        except requests.RequestException as e:
            print("Gemini media error:", model, e)
            _rest(model, REST_SECONDS)
            continue

        if res.status_code in RETRY_STATUS:
            _rest(model, REST_QUOTA_SECONDS if res.status_code == 429 else REST_SECONDS)
            continue
        if res.status_code in (400, 404) and "model" in res.text.lower():
            continue
        if not res.ok:
            print("Gemini media error:", model, res.status_code, res.text[:250])
            return None, "error"

        try:
            parts = res.json()["candidates"][0]["content"]["parts"]
            text = " ".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
        except (KeyError, IndexError, ValueError, TypeError) as e:
            print("Gemini media: رد غير متوقع:", e)
            continue

        _working_model = model
        _rest_until.pop(model, None)
        return text, "ok"

    return None, "error"
