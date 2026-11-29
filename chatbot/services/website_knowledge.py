# بيجيب معلومات الشركة من موقع remaslandeg.com ويحتفظ بيها في كاش، علشان Gemini يرد منها.
# الجلب بيحصل في الخلفية (thread) علشان رد العميل مايستناش الموقع.
import html
import json
import threading
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote

import requests

from chatbot.config import WEBSITE_BASE_URL, WEBSITE_CACHE_HOURS

# الكاش بيتحفظ في فولدر logs (وهو مستبعد من Git)
CACHE_FILE = Path(__file__).resolve().parents[2] / "logs" / "website_cache.json"
HEADERS = {"User-Agent": "RemasLandBot/1.0"}
REQUEST_TIMEOUT = 8

# الصفحات اللي هنقرا منها: (العنوان اللي هيظهر لـ Gemini، آخر جزء في الرابط)
PAGES = [
    ("الصفحة الرئيسية وبيانات التواصل", ""),
    ("من نحن", "من-نحن"),
    ("التصنيع", "التصنيع"),
    ("التجارة والتوزيع", "التجارة-و-التوزيع"),
    ("الجودة", "الجودة"),
    ("تواصل معنا", "تواصل-معنا"),
]

# كلام بيظهر في الموقع ملوش لازمة للبوت
JUNK = ("Jalan Cempaka", "أضف إلى المفضلة", "Already in Wishlist", "Skip to content",
        "جميع الحقوق محفوظة", "Cart")
SKIP_TAGS = {"script", "style", "noscript", "nav", "header", "form", "svg", "button"}

MAX_PAGE_CHARS = 2500
MAX_PRODUCT_CHARS = 8000

_state = {"text": "", "fetched_at": 0.0, "last_attempt": 0.0, "running": False, "loaded": False}
_lock = threading.Lock()


class TextExtractor(HTMLParser):
    """بيطلع النص بس من الـ HTML، ويتخطى القوائم والسكريبتات."""

    def __init__(self):
        super().__init__()
        self.skip_depth = 0
        self.lines = []

    def handle_starttag(self, tag, attrs):
        if tag in SKIP_TAGS:
            self.skip_depth += 1

    def handle_endtag(self, tag):
        if tag in SKIP_TAGS and self.skip_depth:
            self.skip_depth -= 1

    def handle_data(self, data):
        if self.skip_depth == 0:
            text = " ".join(data.split())
            if len(text) > 2 and not any(j in text for j in JUNK):
                self.lines.append(text)


def fetch_page_text(slug, seen):
    """بيجيب نص صفحة واحدة. seen بيمنع تكرار نفس السطر بين الصفحات."""
    url = f"{WEBSITE_BASE_URL}/{quote(slug)}/" if slug else WEBSITE_BASE_URL + "/"
    try:
        res = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        res.raise_for_status()
    except Exception as e:
        print(f"[website] فشل جلب {url}: {e}")
        return ""
    parser = TextExtractor()
    parser.feed(res.text)
    lines = []
    for line in parser.lines:
        if line not in seen:
            seen.add(line)
            lines.append(line)
    return "\n".join(lines)[:MAX_PAGE_CHARS]


def fetch_products():
    """بيجيب المنتجات وأسعارها من WooCommerce Store API (مفتوح للعامة)."""
    lines = []
    for page in range(1, 4):  # لحد 300 منتج
        try:
            res = requests.get(
                f"{WEBSITE_BASE_URL}/wp-json/wc/store/v1/products",
                params={"per_page": 100, "page": page},
                headers=HEADERS, timeout=REQUEST_TIMEOUT,
            )
            if not res.ok:
                print(f"[website] المنتجات: الرد {res.status_code}")
                break
            items = res.json()
        except Exception as e:
            print(f"[website] فشل جلب المنتجات: {e}")
            break

        for item in items:
            name = html.unescape(item.get("name", "")).strip()
            if not name:
                continue
            prices = item.get("prices") or {}
            line = f"- {name}"
            categories = "، ".join(html.unescape(c.get("name", "")) for c in item.get("categories", []))
            if categories:
                line += f" ({categories})"
            if prices.get("price"):
                value = int(prices["price"]) / 10 ** int(prices.get("currency_minor_unit", 2))
                line += f": {value:g} جنيه"
            if item.get("is_in_stock") is False:
                line += " (غير متاح حالياً)"
            lines.append(line)

        if page >= int(res.headers.get("X-WP-TotalPages", 1)):
            break
    return "\n".join(lines)[:MAX_PRODUCT_CHARS]


def build_knowledge():
    seen = set()
    parts = []
    for title, slug in PAGES:
        text = fetch_page_text(slug, seen)
        if text:
            parts.append(f"## {title}\n{text}")
    products = fetch_products()
    if products:
        parts.append(f"## المنتجات والأسعار الحالية (جنيه مصري)\n{products}")
    if parts:
        parts.append(f"## رابط المتجر\n{WEBSITE_BASE_URL}/shop/")
    return "\n\n".join(parts)


def refresh():
    """بيجيب المعلومات من الموقع ويحفظها. بيرجع النص، أو "" لو الموقع مردش كويس."""
    _state["last_attempt"] = time.time()
    text = build_knowledge()
    if len(text) < 200:  # يعني الجلب فشل، نسيب الكاش القديم زي ما هو
        return ""
    _state["text"] = text
    _state["fetched_at"] = time.time()
    try:
        CACHE_FILE.parent.mkdir(exist_ok=True)
        CACHE_FILE.write_text(json.dumps({"fetched_at": _state["fetched_at"], "text": text},
                                         ensure_ascii=False), encoding="utf-8")
    except OSError as e:
        print("[website] مقدرتش أحفظ الكاش:", e)
    return text


def _load_cache_once():
    if _state["loaded"]:
        return
    _state["loaded"] = True
    try:
        data = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        _state["text"], _state["fetched_at"] = data["text"], data["fetched_at"]
    except (OSError, ValueError, KeyError):
        pass  # مفيش كاش لسه


def _worker():
    try:
        refresh()
    except Exception as e:
        print("[website] خطأ في التحديث:", e)
    finally:
        _state["running"] = False


def start_background_refresh():
    """بيشغل التحديث في thread لو مفيش تحديث شغال."""
    with _lock:
        if _state["running"]:
            return
        _state["running"] = True
    threading.Thread(target=_worker, daemon=True).start()


def get_knowledge():
    """بترجع آخر معلومات محفوظة فوراً. لو قديمة، بتحدثها في الخلفية."""
    _load_cache_once()
    now = time.time()
    is_old = now - _state["fetched_at"] > WEBSITE_CACHE_HOURS * 3600
    tried_recently = now - _state["last_attempt"] < 600  # مانحاولش أكتر من مرة كل 10 دقايق
    if is_old and not tried_recently:
        start_background_refresh()
    return _state["text"]
