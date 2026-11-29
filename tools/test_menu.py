# بتجرب البحث في المنيو من التيرمينال: اكتب سؤال وشوف البوت لقى إيه.
# التشغيل:  python tools/test_menu.py            (أو: python tools/test_menu.py "بكام الزبادي اليوناني")
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chatbot.services import menu_search


def show(question):
    result = menu_search.lookup(question)
    print(f"\nالسؤال: {question}")
    print(f"  سؤال عن المنيو؟ {result.is_menu_question} | بيسأل عن السعر؟ {result.price_intent} | عدد المطابق: {result.total_matches}")
    for item in result.items[:5]:
        print(f"    - {item.name} | {item.section} | {item.price:g} جنيه")
    if result.is_menu_question:
        print("\n  الرد المباشر:\n" + "\n".join("    " + line for line in menu_search.format_answer(result).splitlines()))


if len(sys.argv) > 1:
    show(" ".join(sys.argv[1:]))
else:
    while True:
        q = input("\nاكتب سؤال (أو Enter للخروج): ").strip()
        if not q:
            break
        show(q)
