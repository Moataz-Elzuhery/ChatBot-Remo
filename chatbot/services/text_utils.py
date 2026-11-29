import re


def normalize(text: str) -> str:
    """ييشيل التشكيل ويوحد الحروف المتشابهة"""
    text = text.lower().strip()
    text = re.sub(r"[\u064B-\u0652\u0640]", "", text)  
    text = re.sub(r"[إأآا]", "ا", text)
    text = text.replace("ى", "ي").replace("ة", "ه")
    text = re.sub(r"[^\w\s]", " ", text)               
    return re.sub(r"\s+", " ", text)
