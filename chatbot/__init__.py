from flask import Flask
from flask_cors import CORS

from chatbot.config import WA_APP_SECRET, WHATSAPP_ENABLED
from chatbot.admin import bp as admin_bp
from chatbot.dashboard import bp as dashboard_bp
from chatbot.routes import bp
from chatbot.services import website_knowledge


def create_app():
    app = Flask(__name__)
    CORS(app)
    app.register_blueprint(bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(admin_bp)

    # قناة واتساب: مقفولة إلا لو WHATSAPP_ENABLED=true في .env
    if WHATSAPP_ENABLED:
        from chatbot.channels.whatsapp import BluePrint as whatsapp_bp
        app.register_blueprint(whatsapp_bp)
        print("[whatsapp] القناة شغالة على /webhook")
        if not WA_APP_SECRET:
            print("[تحذير] WHATSAPP_APP_SECRET فاضي: أي حد يقدر يبعت طلبات مزيفة للـ webhook. حطه قبل النشر.")

    website_knowledge.start_background_refresh()  # يجيب معلومات الموقع أول ما السيرفر يشتغل
    return app
