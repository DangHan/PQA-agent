"""
Centralized i18n for PQA Release Validation Agent.
Bilingual support: Vietnamese (vi) and English (en).
Default: Vietnamese. Fallback: English if key missing.
"""
from typing import Any, Dict, Optional

from agent.i18n.strings import STRINGS, DEFAULT_LANG, SUPPORTED_LANGS


def t(key: str, lang: Optional[str] = None, **kwargs: Any) -> str:
    """
    Translate key to the selected language.
    - lang: 'vi' | 'en'. If None, uses DEFAULT_LANG.
    - kwargs: optional format params (e.g. n=2, score=100) for {n}, {score} placeholders.
    - Returns translated string. Fallback to English if key missing in selected lang.
    """
    lang = (lang or DEFAULT_LANG).lower().strip()
    if lang not in SUPPORTED_LANGS:
        lang = "en"
    d = STRINGS.get(lang, STRINGS.get("en", {}))
    val = d.get(key)
    if val is None or val == "":
        en_d = STRINGS.get("en", {})
        val = en_d.get(key, key)
    if kwargs:
        try:
            return val.format(**kwargs)
        except (KeyError, ValueError):
            pass
    return val
