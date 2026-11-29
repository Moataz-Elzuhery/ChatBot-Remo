# بيسجل الأسئلة اللي البوت معرفش يرد عليها في ملف Excel
import csv
import threading
from datetime import datetime

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

from chatbot.config import LOG_UNANSWERED, UNANSWERED_LOG

LOG_FILE = UNANSWERED_LOG.with_suffix(".xlsx")
TEMP_FILE = UNANSWERED_LOG.with_name("unanswered_pending.csv")

_lock = threading.Lock()

HEADERS = ["التاريخ", "الوقت", "القناة", "رقم العميل", "الرسالة", "السبب"]
WIDTHS = [14, 12, 12, 20, 60, 14]


def new_file():
    wb = Workbook()
    ws = wb.active
    ws.title = "unanswered"
    ws.sheet_view.rightToLeft = True  

    ws.append(HEADERS)
    for i, cell in enumerate(ws[1]):
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", start_color="2F4B7C")
        cell.alignment = Alignment(horizontal="center")
        ws.column_dimensions[chr(65 + i)].width = WIDTHS[i]

    ws.freeze_panes = "A2"
    return wb


def write_rows(rows):
    if LOG_FILE.exists():
        wb = load_workbook(LOG_FILE)
    else:
        wb = new_file()
    ws = wb.active

    for row in rows:
        ws.append(row)
        n = ws.max_row
        ws.cell(n, 1).number_format = "yyyy-mm-dd"
        ws.cell(n, 2).number_format = "hh:mm:ss"
        ws.cell(n, 4).number_format = "@"  
        ws.cell(n, 5).alignment = Alignment(wrap_text=True)

    ws.auto_filter.ref = "A1:F" + str(ws.max_row)
    wb.save(LOG_FILE)


def get_temp_rows():
    rows = []
    if TEMP_FILE.exists():
        with open(TEMP_FILE, encoding="utf-8-sig", newline="") as f:
            for r in csv.reader(f):
                when = datetime.fromisoformat(r[0])
                rows.append([when.date(), when.time(), r[1], r[2], r[3], r[4]])
    return rows


def log_unanswered(question: str, reason: str, user_id: str = "local"):
    """
    reason ممكن يكون:
      unsure     -> Gemini مش متأكد
      error      -> Gemini حصل فيه خطأ
      rate_limit -> الزائر وصل للحد
      no_api_key -> مفيش مفتاح Gemini
    """
    if not LOG_UNANSWERED:
        return

    if user_id.startswith("wa:"):
        channel, who = "whatsapp", user_id[3:]
    elif user_id.startswith("app:"):
        channel, who = "app", user_id[4:]
    elif user_id.startswith("web:"):
        channel, who = "web", user_id[4:]
    else:
        channel, who = "web", user_id

    now = datetime.now().replace(microsecond=0)
    row = [now.date(), now.time(), channel, who, question, reason]

    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with _lock:
            try:
                old = get_temp_rows()
                write_rows(old + [row])
                if old:
                    TEMP_FILE.unlink()
            except PermissionError:
                with open(TEMP_FILE, "a", encoding="utf-8-sig", newline="") as f:
                    csv.writer(f).writerow([now.isoformat(), channel, who, question, reason])
    except OSError as e:
        print("Could not write log:", e)
