from chatbot.data.intents import INTENTS
from chatbot.services.text_utils import normalize

_prepared = [
    (intent["name"], intent["reply"], [normalize(k) for k in intent["keywords"]])
    for intent in INTENTS
]


def find_intent(message: str):
    """بيرجع (اسم النية، الرد) لو لقى كلمة مفتاحية، وإلا (None, None)."""
    msg = normalize(message)
    best, best_score = (None, None), 0

    for name, reply, keywords in _prepared:
        score = 0
        for kw in keywords:
            if kw in msg:
                score += len(kw.split()) + 1
        if score > best_score:
            best_score = score
            best = (name, reply)
    return best


def find_reply(message: str):
    return find_intent(message)[1]
