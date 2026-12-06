# نقطة التشغيل على السيرفر الحقيقي (بدل run.py).
# التشغيل:  waitress-serve --listen=0.0.0.0:5001 wsgi:app
from chatbot import create_app

app = create_app()
