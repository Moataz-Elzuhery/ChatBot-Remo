# تجربة محادثة كاملة من التيرمينال (بذاكرة): python tools/chat_cli.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chatbot.services.reply_engine import answer

print("اكتب رسايلك (Enter فاضي للخروج). الذاكرة شغالة، جرب: بكام الزبادي اليوناني ثم: وفيه منه حجم تاني؟")
while True:
    text = input("\nإنت: ").strip()
    if not text:
        break
    reply, answered = answer(text, "app:cli-test")
    print("البوت:", reply, "" if answered else "   [لم يُجب]")
