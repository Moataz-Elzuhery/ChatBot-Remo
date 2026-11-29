# صورة شات بوت ريماس لاند
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TZ=Africa/Cairo

WORKDIR /app

# المكتبات الأول (علشان Docker يحتفظ بالطبقة دي لو الكود بس اتغير)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt waitress

COPY . .

# مستخدم عادي بدل root، وفولدرات السجلات والمنيو
RUN useradd --create-home appuser \
    && mkdir -p /app/logs /app/menu \
    && chown -R appuser /app
USER appuser

EXPOSE 5000

# Docker يفحص السيرفر كل 30 ثانية ويعيد تشغيله لو وقع
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=4)" || exit 1

# process واحد (حد الاستخدام والكاش في الذاكرة) و16 thread علشان طلبات Gemini البطيئة مايعطلوش بعض
CMD ["waitress-serve", "--listen=0.0.0.0:5000", "--threads=16", "wsgi:app"]
