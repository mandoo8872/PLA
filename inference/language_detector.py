"""
Palia-Link AI — Language Detector
Detects the source language of OCR text and returns a flag emoji.
"""

import logging

logger = logging.getLogger("palia_link")

# ISO 639-1 → flag emoji mapping (common game chat languages)
LANG_FLAGS: dict[str, str] = {
    "en": "🇺🇸",
    "ja": "🇯🇵",
    "zh-cn": "🇨🇳",
    "zh-tw": "🇹🇼",
    "ko": "🇰🇷",
    "fr": "🇫🇷",
    "de": "🇩🇪",
    "es": "🇪🇸",
    "pt": "🇧🇷",
    "ru": "🇷🇺",
    "it": "🇮🇹",
    "th": "🇹🇭",
    "vi": "🇻🇳",
    "id": "🇮🇩",
    "tr": "🇹🇷",
    "pl": "🇵🇱",
}

DEFAULT_LANG = "en"
DEFAULT_FLAG = "🇺🇸"


def detect_language(text: str) -> tuple[str, str]:
    """
    Detect the language of *text* and return (iso_code, flag_emoji).

    Falls back to ('en', '🇺🇸') on any error or very short input.
    """
    if not text or len(text.strip()) < 3:
        return DEFAULT_LANG, DEFAULT_FLAG

    try:
        from langdetect import detect  # lazy import to keep startup fast

        code: str = detect(text)
        flag = LANG_FLAGS.get(code, "🏳️")
        return code, flag
    except Exception as exc:
        logger.debug("Language detection failed (%s), defaulting to en", exc)
        return DEFAULT_LANG, DEFAULT_FLAG
