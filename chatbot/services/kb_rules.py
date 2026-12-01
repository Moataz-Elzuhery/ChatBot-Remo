# قواعد على الإجابات المعتمدة: المنيو هو المصدر الوحيد للأسعار.
import re

_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
# رقم جنبه كلمة عملة ("75 جنيه" / "75 EGP"). "جم" لوحدها (جرام) مش عملة.
_PRICE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:جنيه|جنية|جنيها|ج\.\s?م|egp|l\.?e\.?)(?![\w])", re.IGNORECASE)

PRICE_ERROR = ('الإجابة فيها سعر. الأسعار بتيجي من المنيو بس، فشيل الرقم أو اكتب '
               '"للأسعار برجاء مراجعة المنيو".')


def contains_price(text):
    return bool(_PRICE.search(text.translate(_ARABIC_DIGITS)))
