import time
from collections import defaultdict, deque

from chatbot.config import GEMINI_LIMIT_PER_HOUR

_calls = defaultdict(deque)


def allow(ip: str) -> bool:
    """هل الزائر ده لسه ينفع يستخدم Gemini ولا وصل للحد؟"""
    now = time.time()
    q = _calls[ip]

    while q and now - q[0] > 3600:
        q.popleft()

    if len(q) >= GEMINI_LIMIT_PER_HOUR:
        return False

    q.append(now)
    return True
