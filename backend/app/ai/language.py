"""Language detection utility for English and Kannada (including Romanized Kannada hints)."""

import re

KANNADA_UNICODE_RE = re.compile(r"[\u0C80-\u0CFF]")

ROMANIZED_KANNADA_TOKENS = {
    "namaskara",
    "namaste",
    "nanna",
    "hesaru",
    "vayasu",
    "vayassu",
    "naanu",
    "nanu",
    "raita",
    "rytha",
    "vidyarthi",
    "yojane",
    "yojana",
    "sahaya",
    "beku",
    "illa",
    "howdu",
    "houdu",
    "dhanyavada",
    "hegiddira",
    "chennagiddini",
    "karnataka",
    "bengaluru",
    "mysuru",
    "daakhalegalu",
    "maahiti",
}


def detect_language(text: str | None, fallback: str = "en") -> tuple[str, float, str]:
    """Detect whether text is Kannada ('kn') or English ('en').

    Returns: (lang_code, confidence, reason)
    """
    if not text or not text.strip():
        lang = fallback if fallback in ("en", "kn") else "en"
        return lang, 0.5, "fallback"

    kn_chars = len(KANNADA_UNICODE_RE.findall(text))
    if kn_chars >= 2:
        return "kn", 0.98, "kannada_script"

    words = set(re.findall(r"[a-zA-Z]+", text.lower()))
    roman_hits = words.intersection(ROMANIZED_KANNADA_TOKENS)
    if len(roman_hits) >= 2 or (len(words) <= 3 and len(roman_hits) == 1):
        return "kn", 0.8, "romanized_kannada"

    if words:
        return "en", 0.9, "english_text"

    lang = fallback if fallback in ("en", "kn") else "en"
    return lang, 0.5, "fallback"
