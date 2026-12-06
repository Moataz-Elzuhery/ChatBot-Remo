# رفع المنيو الرسمي (menu.xlsx) إلى جدول menu_items في Supabase بضغطة زر.
# الاستخدام: python tools/sync_menu_to_supabase.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chatbot.services import menu_search, supabase_client


def main():
    if not supabase_client.is_enabled():
        sys.exit("مفيش SUPABASE_URL أو SUPABASE_SERVICE_ROLE_KEY في ملف .env")

    items = menu_search.load_excel_items()
    if not items:
        sys.exit("ملف المنيو فاضي أو مقدرتش أقراه.")

    rows = [
        {
            "sku": i.sku,
            "group_name": i.group,
            "section": i.section,
            "unit": i.unit,
            "name": i.name,
            "details": i.details,
            "price": i.price,
            "old_price": i.old_price,
            "available": i.available,
        }
        for i in items
    ]
    print(f"جاري رفع {len(rows)} صنف إلى Supabase...")
    if supabase_client.upsert_menu_items(rows):
        print(f"✅ تم رفع/تحديث {len(rows)} صنف بنجاح في جدول menu_items.")
    else:
        sys.exit("❌ فشل الرفع. تأكد إنك نفّذت supabase_schema.sql في SQL Editor في Supabase.")


if __name__ == "__main__":
    main()
