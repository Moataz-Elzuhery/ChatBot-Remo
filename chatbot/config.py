import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# ---------- Gemini ----------
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-flash-lite-latest")
# موديلات احتياطية بتتجرب بالترتيب لو الأساسي وقع أو حصته خلصت
GEMINI_FALLBACK_MODELS = [
    m.strip()
    for m in os.getenv("GEMINI_FALLBACK_MODELS", "gemini-3.5-flash,gemini-3.1-flash-lite,gemini-flash-latest").split(",")
    if m.strip()
]
GEMINI_MODELS = [GEMINI_MODEL] + [m for m in GEMINI_FALLBACK_MODELS if m != GEMINI_MODEL]
GEMINI_TIMEOUT = int(os.getenv("GEMINI_TIMEOUT", "8"))                    # ثواني لكل موديل
GEMINI_LIMIT_PER_HOUR = int(os.getenv("GEMINI_LIMIT_PER_HOUR", "20"))     # لكل مستخدم
GEMINI_LIMIT_PER_IP_HOUR = int(os.getenv("GEMINI_LIMIT_PER_IP_HOUR", "60"))           # لكل IP في الساعة
GEMINI_GLOBAL_LIMIT_PER_HOUR = int(os.getenv("GEMINI_GLOBAL_LIMIT_PER_HOUR", "300"))  # حد كلي للسيرفر في الساعة
GEMINI_GLOBAL_LIMIT_PER_DAY = int(os.getenv("GEMINI_GLOBAL_LIMIT_PER_DAY", "2000"))   # حد كلي للسيرفر في اليوم

# ---------- الحماية والداشبورد ----------
APP_API_KEY = os.getenv("APP_API_KEY", "").strip()
ALLOWED_ORIGINS = [
    o.strip().rstrip("/")
    for o in os.getenv("ALLOWED_ORIGINS", "https://remaslandeg.com,https://www.remaslandeg.com").split(",")
    if o.strip()
]
TRUST_PROXY = os.getenv("TRUST_PROXY", "false").lower() == "true"
DASHBOARD_PATH = "/" + (os.getenv("DASHBOARD_PATH", "/dashboard").strip().strip("/") or "dashboard")
DASHBOARD_MAX_ATTEMPTS = int(os.getenv("DASHBOARD_MAX_ATTEMPTS", "5"))
DASHBOARD_LOCKOUT_SECONDS = int(os.getenv("DASHBOARD_LOCKOUT_SECONDS", "900"))

# ---------- موقع الشركة (مصدر المعلومات) ----------
WEBSITE_BASE_URL = os.getenv("WEBSITE_BASE_URL", "https://remaslandeg.com").rstrip("/")
WEBSITE_CACHE_HOURS = float(os.getenv("WEBSITE_CACHE_HOURS", "6"))

# ---------- بيانات التواصل (بتظهر للعميل في ردود البوت) ----------
HOTLINE = os.getenv("HOTLINE", "15446")
SUPPORT_PHONE = os.getenv("SUPPORT_PHONE", "0122560550")
SUPPORT_EMAIL = os.getenv("SUPPORT_EMAIL", "Info@remaslandeg.com")

# ---------- عام ----------
MAX_MESSAGE_LENGTH = 500
LOG_UNANSWERED = os.getenv("LOG_UNANSWERED", "true").lower() == "true"
UNANSWERED_LOG = BASE_DIR / "logs" / "unanswered.csv"
# عدد التقييمات الإيجابية (بدون أي تقييم سلبي ولا أسعار) لاعتماد رد Gemini تلقائياً في الـ RAG (0 = يدوي فقط)
AUTO_LEARN_MIN_LIKES = int(os.getenv("AUTO_LEARN_MIN_LIKES", "3"))

# ---------- واتساب ----------
WHATSAPP_ENABLED = os.getenv("WHATSAPP_ENABLED", "false").lower() == "true"
WHATSAPP = os.getenv("WHATSAPP_NUMBER", "")   # رقم الدعم الحقيقي. لو فاضي مش هيظهر لينك واتساب في الردود
WA_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN", "")
WA_PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
WA_VERIFY_TOKEN = os.getenv("WHATSAPP_VERIFY_TOKEN", "")
WA_APP_SECRET = os.getenv("WHATSAPP_APP_SECRET", "")
WA_API_VERSION = os.getenv("WHATSAPP_API_VERSION", "v23.0")

# ---------- Supabase (اختياري: منيو + ذاكرة محادثات دائمة + History لـ Flutter) ----------
SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
SUPABASE_TIMEOUT = float(os.getenv("SUPABASE_TIMEOUT", "6"))
SUPABASE_MENU_CACHE_SECONDS = int(os.getenv("SUPABASE_MENU_CACHE_SECONDS", "300"))
