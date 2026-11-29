# للتجربة على جهازك بس. على سيرفر الشركة استخدم wsgi.py (شوف DEPLOY.md).
import os

from chatbot import create_app

app = create_app()

if __name__ == "__main__":
    # الـ debug مقفول افتراضياً. للتطوير بس: set FLASK_DEBUG=1
    app.run(debug=os.getenv("FLASK_DEBUG") == "1", port=5000)
