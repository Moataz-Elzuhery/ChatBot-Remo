import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chatbot.services import website_knowledge

text = website_knowledge.refresh()
if not text:
    sys.exit("مقدرتش أجيب معلومات كفاية من الموقع (شوف رسايل [website] فوق).")
print(text)
print(f"\n--- {len(text)} حرف | اتحفظت في {website_knowledge.CACHE_FILE} ---")
