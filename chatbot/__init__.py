import os

from flask import Flask
from flask_cors import CORS

from chatbot import config
from chatbot.admin import bp as admin_bp
from chatbot.channels.flutter import bp as flutter_bp
from chatbot.config import WA_APP_SECRET, WHATSAPP_ENABLED
from chatbot.dashboard import bp as dashboard_bp
from chatbot.routes import bp
from chatbot.services import supabase_client, website_knowledge


def get_dashboard_path() -> str:
    raw = os.getenv("DASHBOARD_PATH", config.DASHBOARD_PATH).strip().strip("/")
    return "/" + (raw or "dashboard")


def create_app():
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024  # حد أقصى 8 ميجا لحماية السيرفر من الطلبات الضخمة

    allowed_raw = os.getenv("ALLOWED_ORIGINS")
    allowed_origins = (
        [o.strip().rstrip("/") for o in allowed_raw.split(",") if o.strip()]
        if allowed_raw is not None
        else config.ALLOWED_ORIGINS
    )
    CORS(app, resources={
        r"/chat": {"origins": allowed_origins},
        r"/chat/.*": {"origins": allowed_origins},
        r"/api/flutter/.*": {"origins": allowed_origins},
    })

    dashboard_path = get_dashboard_path()
    app.register_blueprint(bp)
    app.register_blueprint(flutter_bp)
    app.register_blueprint(dashboard_bp, url_prefix=dashboard_path)
    app.register_blueprint(admin_bp, url_prefix=dashboard_path)

    if supabase_client.is_enabled():
        print("[supabase] متفعل: المنيو وذاكرة المحادثات شغالين على Supabase Postgres")

    if not os.getenv("APP_API_KEY", "").strip():
        print("[تحذير] APP_API_KEY فاضي: نقطة /chat مفتوحة بدون مفتاح تطبيق. ضيفه في .env قبل النشر.")

    # قناة واتساب: مقفولة إلا لو WHATSAPP_ENABLED=true في .env
    if WHATSAPP_ENABLED:
        from chatbot.channels.whatsapp import BluePrint as whatsapp_bp
        app.register_blueprint(whatsapp_bp)
        print("[whatsapp] القناة شغالة على /webhook")
        if not WA_APP_SECRET:
            print("[تحذير] WHATSAPP_APP_SECRET فاضي: أي حد يقدر يبعت طلبات مزيفة للـ webhook. حطه قبل النشر.")

    website_knowledge.start_background_refresh()  # يجيب معلومات الموقع أول ما السيرفر يشتغل
    return app
