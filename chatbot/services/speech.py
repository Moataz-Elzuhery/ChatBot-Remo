# بيجهز نسخة من الرد مناسبة للقراءة بصوت عالي (للتطبيق).
# الرد المكتوب بيفضل زي ما هو، والنسخة دي بتتبعت في حقل "speech".
import re

LIMIT = 450   # أقصى طول للجزء اللي بيتقري (الباقي مكتوب قدام العميل)
MORE = " والتفاصيل مكتوبة قدام حضرتك."


def to_speech(text, limit=LIMIT):
    sentences = []
    for line in text.splitlines():
        if not line.strip() or line.startswith("   "):          # سطور التفاصيل الطويلة (مكونات العروض) مش بتتقرا
            continue
        if line.strip().startswith("الأسعار حسب المنيو"):         # ملحوظة الأسعار مكتوبة بس
            continue
        sentences.append(line.strip().lstrip("•").strip().rstrip(".:،"))
    speech = ". ".join(s for s in sentences if s)

    speech = re.sub(r"https?://\S+", "", speech)
    speech = re.sub(r"\S+@\S+", "البريد الإلكتروني المكتوب", speech)               # الإيميل بيتقري غلط
    speech = re.sub(r"remaslandeg\.com(/\S*)?", "موقع ريماس لاند", speech)
    speech = re.sub(r"\d{5,}", lambda m: " ".join(m.group()), speech)             # أرقام التليفونات رقم رقم
    speech = re.sub(r"\s+", " ", speech).strip()

    if len(speech) > limit:
        cut = speech[:limit]
        stop = max(cut.rfind(". "), cut.rfind("؟ "), cut.rfind("! "))
        speech = (cut[:stop] if stop > limit // 3 else cut).rstrip(" .،") + "." + MORE
    return speech
