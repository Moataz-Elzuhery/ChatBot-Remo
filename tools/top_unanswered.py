from collections import Counter

from openpyxl import load_workbook

from chatbot.services.question_logger import LOG_FILE
from chatbot.services.text_utils import normalize


def main():
    if not LOG_FILE.exists():
        print("لسه مفيش أسئلة اتسجلت.")
        return

    counter = Counter()
    original = {}
    ws = load_workbook(LOG_FILE, read_only=True).active
    for row in ws.iter_rows(min_row=2, values_only=True):
        question = row[4]  # عمود الرسالة
        if not question:
            continue
        key = normalize(str(question))
        counter[key] += 1
        original.setdefault(key, question)

    print(f"إجمالي الأسئلة: {sum(counter.values())}\n")
    for key, count in counter.most_common(20):
        print(f"{count:>4}  {original[key]}")


if __name__ == "__main__":
    main()
