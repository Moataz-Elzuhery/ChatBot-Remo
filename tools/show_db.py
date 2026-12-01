# بيعرض اللي البوت سجله: أكتر الأسئلة تكراراً (مجمعة) وآخر الأسئلة.   python tools/show_db.py
import sys
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chatbot.services import store

if not store.DB_FILE.exists():
    sys.exit("لسه مفيش قاعدة بيانات. اسأل البوت سؤال ميعرفش يرد عليه الأول.")

with closing(store.connect()) as db:
    total = db.execute("SELECT COUNT(*) FROM questions WHERE reason != 'gemini_answer'").fetchone()[0]
    groups = db.execute("SELECT COUNT(*) FROM clusters").fetchone()[0]
    print(f"إجمالي الأسئلة غير المجابة: {total} | مجمعة في {groups} مجموعة\n")

    print("أكتر المجموعات تكراراً:")
    for c in store.top_clusters(15):
        print(f"  ×{c['count']:<3} {c['label']}   (آخر مرة: {c['last_seen']})")

    print("\nآخر 10 أسئلة:")
    for r in db.execute("SELECT ts, channel, user, text, reason FROM questions WHERE reason != 'gemini_answer' ORDER BY id DESC LIMIT 10"):
        print(f"  {r['ts']} | {r['channel']:<8} | {r['user'][:12]:<12} | {r['reason']:<10} | {r['text']}")

print("\nملحوظة: الأسئلة اللي Gemini جاوب عليها مش بتتسجل هنا، لأن البوت لسه مابيتعلمش منها (المرحلة 3).")
