# بحث في منيو ريماس لاند (ملف الإكسل) علشان البوت يجاوب على الأصناف والأسعار من بيانات حقيقية.
# الفكرة (RAG): نجيب الأصناف المرتبطة بسؤال العميل الأول (retrieval)، وبعدين نرد منها.
import difflib
import hashlib
import math
import os
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

from chatbot import config
from chatbot.services import supabase_client
from chatbot.services.text_utils import normalize

# مكان ملف المنيو. لو عدلت الأسعار استبدل الملف بس، والبوت هيقراه تاني لوحده (من غير restart)
MENU_FILE = Path(os.getenv("MENU_FILE", Path(__file__).resolve().parents[1] / "data" / "menu.xlsx"))
SHEET_NAME = "قاعدة البيانات الموحدة"
HEADER_ROWS = 2                 # الصف 1 عنوان الشيت، والصف 2 أسماء الأعمدة
AVAILABLE = {"متاح", "نشط"}      # أي حالة تانية يعني الصنف مش متاح

PRICE_NOTE = "الأسعار حسب المنيو الحالي وقد تتغير، وللتأكيد يمكن لحضرتك التواصل مع الخط الساخن 15446."

# كلمات بتدل إن العميل بيسأل عن السعر
PRICE_WORDS = {"سعر", "اسعار", "بكام", "كام", "ثمن", "تمن", "تكلفه", "تكاليف", "price"}

# كلام عادي مالوش لازمة في البحث (مكتوب بعد التطبيع)
STOPWORDS = {
    "ايه", "اي", "هو", "هي", "ده", "دي", "دا", "انا", "انت", "عندكم", "عندك", "عند", "فيه", "في",
    "من", "علي", "عن", "مع", "لو", "ممكن", "سمحت", "عايز", "عاوز", "عايزه", "عاوزه", "نفسي",
    "محتاج", "اعرف", "قولي", "قول", "كل", "بتاع", "بتاعت", "يعني", "طيب", "يا", "او", "لا",
    "هل", "اللي", "الي", "بس", "كمان", "تاني", "لسه", "ليا", "لينا", "عليكم", "لكم",
    # تحية ومجاملة واسم الشركة
    "مرحبا", "اهلا", "اهلين", "هاي", "هلو", "السلام", "صباح", "مساء", "الخير", "النور", "ازيك",
    "شكرا", "معلش", "اذنك", "حضرتك", "فندم", "استاذ", "باشا", "ريماس", "لاند", "ريماسلاند",
}

# وزن كلمة السؤال حسب مكان ما لقيناها: في اسم الصنف أهم من القسم أهم من التفاصيل
NAME_WEIGHT, SECTION_WEIGHT, DETAILS_WEIGHT = 1.0, 0.6, 0.3

# اسم وحدة التسعير في الإكسل -> الصيغة اللي هتظهر للعميل
UNIT_TEXT = {
    "سعر 1/4 الكيلو": "ربع كيلو",
    "سعر القطعة / البولة": "للقطعة",
    "سعر العبوة": "",
    "سعر العبوة / القطعة": "",
    "سعر الباقة / العرض": "",
}


@dataclass
class MenuItem:
    sku: str
    group: str
    section: str
    unit: str
    name: str
    details: str
    price: float
    old_price: float
    available: bool


@dataclass
class MenuResult:
    items: list              # أقرب الأصناف لسؤال العميل (الأحسن الأول)
    price_intent: bool       # العميل بيسأل عن السعر؟
    is_menu_question: bool   # السؤال فعلاً عن صنف في المنيو؟
    total_matches: int       # كام صنف طابق قبل ما نقص القائمة


# ------------------------------------------------------------------
# 1) تحميل الملف وبناء الفهرس
# ------------------------------------------------------------------
_cache = {
    "source": None, "mtime": None, "loaded_at": 0.0, "refreshed_wall": 0.0,
    "digest": None, "error": "", "refreshing": False,
    "items": [], "index": [], "vocab": [], "idf": {}, "overview": "",
}
_bg_lock = threading.Lock()


def invalidate_cache():
    _cache.update(
        source=None, mtime=None, loaded_at=0.0, refreshed_wall=0.0,
        digest=None, error="", refreshing=False,
        items=[], index=[], vocab=[], idf={}, overview="",
    )


def _digest(items):
    raw = "|".join(
        f"{i.sku}~{i.group}~{i.section}~{i.unit}~{i.name}~{i.details}~{i.price}~{i.old_price}~{i.available}"
        for i in items
    )
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def tokenize(text):
    """بيقسم النص لكلمات نضيفة: من غير كلام عادي، ومن غير 'ال' و'بال' في الأول."""
    words = []
    for word in normalize(text).split():
        if word in STOPWORDS or word in PRICE_WORDS or word[1:] in PRICE_WORDS:   # "وبكام" = "و" + "بكام"
            continue
        for prefix in ("وال", "بال", "كال", "لل", "ال"):
            if word.startswith(prefix) and len(word) > len(prefix) + 2:
                word = word[len(prefix):]
                break
        if len(word) > 1:
            words.append(word)
    return words


def _to_number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _clean(value):
    text = "" if value is None else str(value).strip()
    return "" if text == "-" else text


def _build_overview(items):
    """ملخص قصير للمنيو (المجموعات وأقسامها) علشان Gemini يعرف الصورة الكاملة."""
    groups = {}
    for item in items:
        groups.setdefault(item.group, []).append(item)
    lines = []
    for group, group_items in groups.items():
        sections = list(dict.fromkeys(i.section for i in group_items))[:8]
        lines.append(f"- {group} ({len(group_items)} صنف): " + "، ".join(sections))
    return "\n".join(lines)


def _index_items(items, source, mtime=None):
    sig = _digest(items)
    if sig == _cache["digest"] and _cache["source"] == source and _cache["items"]:
        _cache.update(mtime=mtime, loaded_at=time.monotonic(), refreshed_wall=time.time(), error="")
        return _cache["items"]

    # الفهرس: كلمات كل صنف مقسمة حسب مكانها
    index, doc_freq = [], {}
    for item in items:
        fields = {
            "name": set(tokenize(item.name)),
            "section": set(tokenize(item.section + " " + item.group)),
            "details": set(tokenize(item.details)),
        }
        index.append(fields)
        for word in set().union(*fields.values()):
            doc_freq[word] = doc_freq.get(word, 0) + 1

    # idf: الكلمة النادرة (زي كافيار) أهم من الكلمة الشائعة (زي طبيعي)
    idf = {w: math.log(1 + len(items) / df) for w, df in doc_freq.items()}
    _cache.update(
        source=source, mtime=mtime, loaded_at=time.monotonic(), refreshed_wall=time.time(),
        digest=sig, error="", items=items, index=index, vocab=list(idf), idf=idf,
        overview=_build_overview(items),
    )
    return items


def load_excel_items():
    """بيقرا الأصناف من ملف menu.xlsx (بيستخدمه البحث المحلي وسكربت الرفع لـ Supabase)."""
    try:
        sheet = load_workbook(MENU_FILE, read_only=True, data_only=True)[SHEET_NAME]
    except Exception as e:
        print("[menu] مقدرتش أفتح الشيت:", e)
        return []

    items, seen = [], set()
    for row in sheet.iter_rows(min_row=HEADER_ROWS + 1, values_only=True):
        # الأعمدة: كود، مجموعة، قسم، وحدة، اسم، تفاصيل، سعر حالي، سعر أصلي، ... ، حالة (آخر عمود)
        if not row or not row[4]:
            continue
        price = _to_number(row[6])
        if price is None:
            continue
        item = MenuItem(
            sku=_clean(row[0]), group=_clean(row[1]), section=_clean(row[2]), unit=_clean(row[3]),
            name=_clean(row[4]), details=_clean(row[5]), price=price,
            old_price=_to_number(row[7]) or price, available=_clean(row[11]) in AVAILABLE,
        )
        key = (normalize(item.name), item.price)   # الصنف المتكرر بنفس الاسم والسعر بنشيله
        if key not in seen:
            seen.add(key)
            items.append(item)
    return items


def _load_from_supabase():
    rows = supabase_client.fetch_menu_items()
    if not rows:
        return None
    items, seen = [], set()
    for r in rows:
        name = _clean(r.get("name"))
        price = _to_number(r.get("price"))
        if not name or price is None:
            continue
        item = MenuItem(
            sku=_clean(r.get("sku")), group=_clean(r.get("group_name")), section=_clean(r.get("section")),
            unit=_clean(r.get("unit")), name=name, details=_clean(r.get("details")), price=price,
            old_price=_to_number(r.get("old_price")) or price, available=bool(r.get("available", True)),
        )
        key = (normalize(item.name), item.price)
        if key not in seen:
            seen.add(key)
            items.append(item)
    return items or None


def _refresh_supabase_sync():
    sb_items = _load_from_supabase()
    if sb_items:
        print(f"[menu] اتحمل {len(sb_items)} صنف من Supabase")
        _index_items(sb_items, source="supabase")
        return True
    _cache["error"] = "جدول menu_items فاضي أو تعذّر الاتصال بـ Supabase"
    return False


def _refresh_supabase_bg():
    with _bg_lock:
        if _cache["refreshing"]:
            return
        _cache["refreshing"] = True

    def _work():
        try:
            _refresh_supabase_sync()
        finally:
            _cache["refreshing"] = False

    threading.Thread(target=_work, daemon=True).start()


def _load():
    """لو Supabase متفعل بيجيب المنيو منه (بكاش + تحديث في الخلفية)، وإلا بيقرا من menu.xlsx لو اتغير."""
    if supabase_client.is_enabled():
        if _cache["source"] == "supabase" and _cache["items"]:
            if (time.monotonic() - _cache["loaded_at"]) >= config.SUPABASE_MENU_CACHE_SECONDS:
                _refresh_supabase_bg()   # بنرد بالنسخة الحالية والتحديث في الخلفية عشان العميل مايستناش
            return _cache["items"]
        if _refresh_supabase_sync():
            return _cache["items"]
        # لو Supabase فاضي أو فيه مشكلة مؤقتة: بنكمل من menu.xlsx عشان البوت مايقفش

    try:
        mtime = MENU_FILE.stat().st_mtime
    except OSError:
        print("[menu] ملف المنيو مش موجود:", MENU_FILE)
        return _cache["items"]
    if _cache["source"] == "excel" and mtime == _cache["mtime"]:
        return _cache["items"]

    items = load_excel_items()
    if not items:
        return _cache["items"]
    print(f"[menu] اتحمل {len(items)} صنف من {MENU_FILE.name}")
    return _index_items(items, source="excel", mtime=mtime)


def refresh_now():
    """تحديث فوري للمنيو (زرار في الداشبورد). بترجع (نجح؟، رسالة)."""
    if supabase_client.is_enabled():
        if _refresh_supabase_sync():
            return True, f"اتحدث المنيو من Supabase ({len(_cache['items'])} صنف)."
        return False, f"مقدرتش أحدث من Supabase: {_cache['error']}"
    _cache["mtime"] = None
    items = _load()
    return True, f"اتحمل المنيو من ملف الإكسل ({len(items)} صنف)."


def menu_info():
    """معلومات عن مصدر المنيو الحالي (للداشبورد وصفحة الحالة). مفيش أسرار هنا."""
    if not _cache["items"]:
        _load()
    if supabase_client.is_enabled() and _cache["source"] == "supabase":
        label = "supabase (menu_items)"
    elif supabase_client.is_enabled():
        label = "xlsx (احتياطي: Supabase مش متاح)"
    else:
        label = "xlsx (محلي)"
    ts = _cache["refreshed_wall"] or (_cache["mtime"] or 0)
    return {
        "source": label,
        "count": len(_cache["items"]),
        "refreshed_at": datetime.fromtimestamp(ts).isoformat(timespec="seconds") if ts else "",
        "error": _cache["error"],
        "refresh_minutes": max(1, round(config.SUPABASE_MENU_CACHE_SECONDS / 60)),
    }


# ------------------------------------------------------------------
# 2) البحث
# ------------------------------------------------------------------
def lookup(message):
    """بيدور في المنيو على سؤال العميل ويرجع MenuResult."""
    items = _load()
    price_intent = any(w in PRICE_WORDS or w[1:] in PRICE_WORDS for w in normalize(message).split())
    empty = MenuResult([], price_intent, False, 0)
    if not items:
        return empty

    vocab, idf, index = _cache["vocab"], _cache["idf"], _cache["index"]
    default_idf = max(idf.values())            # كلمة مش معروفة = كلمة نادرة جداً

    # كلمات السؤال: لو الكلمة مش موجودة بالظبط نجرب أقرب كلمة (علشان الغلطات الإملائية)
    wanted, total_weight = [], 0.0
    for word in tokenize(message):
        if word not in idf and len(word) >= 5:
            close = difflib.get_close_matches(word, vocab, n=1, cutoff=0.78)
            word = close[0] if close else word
        if word in idf:
            wanted.append(word)
        total_weight += idf.get(word, default_idf)
    if not wanted:
        return empty

    # درجة كل صنف = مجموع أوزان الكلمات اللي لقيناها فيه
    scored = []
    for position, fields in enumerate(index):
        score = 0.0
        for word in wanted:
            if word in fields["name"]:
                score += idf[word] * NAME_WEIGHT
            elif word in fields["section"]:
                score += idf[word] * SECTION_WEIGHT
            elif word in fields["details"]:
                score += idf[word] * DETAILS_WEIGHT
        if score > 0:
            scored.append((score, position))
    if not scored:
        return empty

    scored.sort(key=lambda pair: (-pair[0], pair[1]))   # الأعلى درجة، وعند التساوي ترتيب الشيت
    best = scored[0][0]
    close_ones = [pos for score, pos in scored if score >= best * 0.7][:80]
    coverage = best / total_weight                       # الأحسن غطى كام % من كلام العميل؟
    return MenuResult([items[p] for p in close_ones], price_intent, coverage >= 0.55, len(close_ones))


# ------------------------------------------------------------------
# 3) تجهيز الرد
# ------------------------------------------------------------------
def _number(value):
    return f"{value:g}"


def _count_text(n):
    if n == 1:
        return "صنف واحد"
    if n == 2:
        return "صنفين"
    return f"{n} أصناف" if n <= 10 else f"{n} صنف"


def _item_line(item):
    line = f"• {item.name}: {_number(item.price)} جنيه"
    unit = UNIT_TEXT.get(item.unit, item.unit.replace("سعر ", ""))
    if unit:
        line += f" ({unit})"
    if item.old_price > item.price:
        line += f" بدل {_number(item.old_price)}"
    if not item.available:
        line += " - غير متاح حالياً"
    if item.details and len(item.details) <= 130 and normalize(item.details) not in normalize(item.name):
        line += f"\n   {item.details}"
    return line


def _format_summary(result):
    """لما النتايج كتير (زي 'الحلويات')، بنعرض الأقسام ونطاق أسعار كل قسم."""
    sections = {}
    for item in result.items:
        sections.setdefault(item.section, []).append(item.price)
    lines = ["عندنا أصناف متنوعة في الموضوع ده يا فندم، وده ملخص أقسامها وأسعارها:"]
    for section, prices in list(sections.items())[:8]:
        low, high = min(prices), max(prices)
        price_text = f"{_number(low)} جنيه" if low == high else f"من {_number(low)} لـ {_number(high)} جنيه"
        lines.append(f"• {section} ({_count_text(len(prices))}): {price_text}")
    lines.append("اكتب اسم الصنف اللي يهم حضرتك وأقولك سعره بالظبط.")
    lines.append(PRICE_NOTE)
    return "\n".join(lines)


def format_answer(result, limit=5):
    """رد مباشر من بيانات المنيو (من غير Gemini)."""
    if result.total_matches > 12:
        return _format_summary(result)
    shown = result.items[:limit]
    lines = ["بالتأكيد يا فندم، دي الأصناف المتاحة:" if len(shown) > 1 else "بالتأكيد يا فندم:"]
    lines += [_item_line(item) for item in shown]
    rest = result.total_matches - len(shown)
    if rest > 0:
        lines.append(f"وفيه {rest} أصناف تانية قريبة، اكتب اسم الصنف اللي يهم حضرتك وأقولك سعره.")
    lines.append(PRICE_NOTE)
    return "\n".join(lines)


def context_for(result):
    """النص اللي بنبعته لـ Gemini: ملخص المنيو + الأصناف المرتبطة بالسؤال."""
    _load()
    parts = ["## المنيو الرسمي لريماس لاند (أسعار بالجنيه المصري، هي المرجع الأول للأسعار)",
             _cache["overview"]]
    if result.items:
        parts.append("### أصناف مرتبطة بسؤال العميل")
        for item in result.items[:12]:
            row = f"- {item.name} | {item.section} | {_number(item.price)} جنيه"
            if item.unit:
                row += f" | {item.unit}"
            if item.old_price > item.price:
                row += f" | السعر قبل الخصم {_number(item.old_price)}"
            if item.details:
                row += f" | {item.details}"
            if not item.available:
                row += " | غير متاح حالياً"
            parts.append(row)
    return "\n".join(p for p in parts if p)


# ------------------------------------------------------------------
# 4) العروض: رد تفاعلي من بيانات المنيو
# ------------------------------------------------------------------
OFFER_ROOTS = ("عروض", "عرض", "باقات", "باقه", "خصم", "تخفيض", "اوفر")


def is_offers_question(message):
    """العميل بيسأل عن العروض بشكل عام؟"""
    text = normalize(message)
    return any(root in text for root in OFFER_ROOTS)


def offers_answer(limit=4):
    """بيعرض أكبر العروض توفيراً من المنيو، وبيفتح الكلام على باقي الأقسام."""
    items = _load()
    offers = [i for i in items if "عروض" in normalize(i.group) and i.available]
    if not offers:
        return None
    offers.sort(key=lambda i: i.old_price - i.price, reverse=True)   # الأكتر توفيراً الأول

    lines = ["بكل سرور يا فندم، من أبرز العروض المتاحة حالياً:"]
    for item in offers[:limit]:
        line = f"• {item.name}: {_number(item.price)} جنيه"
        if item.old_price > item.price:
            line += f" بدل {_number(item.old_price)}"
        if item.details and len(item.details) <= 130:
            line += f"\n   {item.details}"
        lines.append(line)
    if len(offers) > limit:
        lines.append(f"وفيه عروض أخرى متاحة أيضاً (عددها {len(offers) - limit}).")

    # أكبر 3 أقسام (من غير الأقسام المتشابهة زي "فريش" و"فريش طبيعية")
    counts = {}
    for item in items:
        if "عروض" not in normalize(item.group):
            counts[item.group] = counts.get(item.group, 0) + 1
    others = []
    for group in sorted(counts, key=counts.get, reverse=True):
        if not any(group in kept or kept in group for kept in others):
            others.append(group)
    if others:
        lines.append("ولو حضرتك مهتم بصنف معين، أقدر أوضح لك الأسعار في: " + "، ".join(others[:3]) + ".")
    lines.append(PRICE_NOTE)
    return "\n".join(lines)
