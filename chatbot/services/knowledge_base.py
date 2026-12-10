# البحث في الإجابات المعتمدة (قاعدة المعرفة). ده قلب التعلم (RAG):
# البوت بيجيب الإجابة المعتمدة الأقرب لسؤال العميل (retrieval)، وبيرد بيها أو بيدّيها لـ Gemini كمرجع.
# بيتعلم من اللي المسؤول اعتمده بس، ومن غير ما يعتمد على ردود Gemini القديمة.
import difflib
import math
from dataclasses import dataclass

from chatbot.services import store
from chatbot.services.menu_search import tokenize

DIRECT_LIMIT = 0.7     # تشابه قوي: نرد بالإجابة المعتمدة زي ما هي (من غير Gemini)
CONTEXT_LIMIT = 0.4    # تشابه متوسط: بنديها لـ Gemini كمرجع
FALLBACK_LIMIT = 0.5   # لو Gemini مش متاح: نرد بيها لو التشابه كده أو أكتر


@dataclass
class KbMatch:
    entry: dict      # الإجابة المعتمدة (id, question, answer, ...)
    score: float     # 0 لـ 1


_cache = {"version": None, "forms": [], "idf": {}, "vocab": []}


def _load():
    """بيبني الفهرس من الإجابات المفعّلة، ولو اتغيرت حاجة (إضافة/تعديل/تعطيل) بيعيد بناءه."""
    version = store.kb_version()
    if version == _cache["version"]:
        return

    forms, doc_freq = [], {}
    for entry in store.list_kb():
        if not entry["active"]:
            continue
        # كل صيغة للسؤال (الأساسية والتانية) بتتعامل كفقرة لوحدها
        texts = [entry["question"]] + [line for line in entry["variants"].splitlines() if line.strip()]
        for text in texts:
            words = set(tokenize(text))
            if words:
                forms.append((entry, words))
                for word in words:
                    doc_freq[word] = doc_freq.get(word, 0) + 1

    idf = {w: math.log(1 + len(forms) / n) for w, n in doc_freq.items()}   # الكلمة النادرة أهم
    _cache.update(version=version, forms=forms, idf=idf, vocab=list(idf))


def search(message, limit=3):
    """بترجع أقرب الإجابات المعتمدة (الأقرب الأول). فاضية لو مفيش حاجة قريبة."""
    _load()
    forms, idf, vocab = _cache["forms"], _cache["idf"], _cache["vocab"]
    if not forms:
        return []
    default_idf = max(idf.values())          # كلمة مش في قاعدة المعرفة = كلمة نادرة

    wanted = set()
    for word in tokenize(message):
        if word not in idf and len(word) >= 5:           # غلطة إملائية بسيطة
            close = difflib.get_close_matches(word, vocab, n=1, cutoff=0.8)
            word = close[0] if close else word
        wanted.add(word)
    if not wanted:
        return []

    weight = lambda w: idf.get(w, default_idf)
    best = {}
    for entry, words in forms:
        common = wanted & words
        if not common:
            continue
        # تشابه موزون: كلمات السؤال المشتركة / كل الكلمات (الكلمات الزيادة بتقلل الثقة)
        sim = sum(weight(w) for w in common) / sum(weight(w) for w in wanted | words)
        likes = int(entry.get("likes") or 0)
        dislikes = int(entry.get("dislikes") or 0)
        # نفضّل الإجابات اللي عجبت العملاء ونقلل ثقة الإجابات اللي جالها تقييم سلبي
        quality_adj = min(0.10, likes * 0.02) - min(0.25, dislikes * 0.08)
        adjusted = max(0.0, min(1.0, sim + quality_adj))
        if adjusted > best.get(entry["id"], (0, None))[0]:
            best[entry["id"]] = (adjusted, entry)

    ranked = sorted(best.values(), key=lambda pair: -pair[0])[:limit]
    return [KbMatch(entry, round(score, 3)) for score, entry in ranked]


def context_for(matches):
    """النص اللي بنبعته لـ Gemini: الإجابات المعتمدة القريبة من السؤال."""
    close = [m for m in matches if m.score >= CONTEXT_LIMIT]
    if not close:
        return ""
    lines = ["## إجابات معتمدة من إدارة ريماس لاند (مرجع موثوق: لو سؤال العميل قريب منها استخدمها بنفس المعنى)"]
    for match in close:
        lines.append(f"- لو اتسألت: {match.entry['question']}\n  الإجابة المعتمدة: {match.entry['answer']}")
    return "\n".join(lines)
