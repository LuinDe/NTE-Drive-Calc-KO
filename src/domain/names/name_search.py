# 为中文名称提供大小写不敏感的原文、全拼和拼音首字母匹配，不依赖界面。
from __future__ import annotations


def match_pinyin(name: str, filt: str) -> bool:
    """共享名称检索规则，缺少拼音依赖时仍保留原文匹配。"""
    if not filt:
        return True
    keyword = filt.lower()
    text = str(name or "").lower()
    if keyword in text:
        return True
    if _korean_match(name, filt):  # KO overlay: Hangul/choseong query vs the Korean display name
        return True
    try:
        from pypinyin import Style, lazy_pinyin

        parts = lazy_pinyin(str(name), style=Style.NORMAL)
        if keyword in "".join(parts).lower():
            return True
        return keyword in "".join(part[0] for part in parts if part).lower()
    except ImportError:
        return False


def _korean_match(name, filt) -> bool:
    # KO overlay: only a query that contains Hangul can match here, and only while the overlay is active
    # (src.i18n_search.matches is False otherwise), so Chinese/pinyin matching stays exactly upstream's.
    if not any("\u1100" <= ch <= "\u11ff" or "\u3130" <= ch <= "\u318f" or "\uac00" <= ch <= "\ud7a3" for ch in filt):
        return False
    try:
        from src.i18n_search import matches
    except ImportError:
        return False
    return matches(name, filt)
