"""
language_detector.py — Lightweight language detection for incoming messages.

In a global hospitality context, guests write in Hindi, Russian, French, German, etc.
This module detects the language and flags it in the pipeline so Claude can reply
in the same language — a massive UX win for non-English speaking guests.
"""

import re
from typing import Literal

LanguageCode = Literal["en", "hi", "fr", "de", "ru", "es", "pt", "ar", "unknown"]

# Lightweight character-set heuristics (no external library required)
_SCRIPT_PATTERNS: list[tuple[LanguageCode, str]] = [
    # Devanagari (Hindi, Marathi)
    ("hi", r"[\u0900-\u097F]"),
    # Arabic / Urdu script
    ("ar", r"[\u0600-\u06FF]"),
    # Cyrillic (Russian etc.)
    ("ru", r"[\u0400-\u04FF]"),
    # Latin-script language keyword hints
    ("fr", r"\b(bonjour|merci|s'il vous plaît|disponible|chambre|tarif)\b"),
    ("de", r"\b(hallo|danke|verfügbar|zimmer|preis|buchung)\b"),
    ("es", r"\b(hola|gracias|disponible|habitación|precio|reserva)\b"),
    ("pt", r"\b(olá|obrigado|disponível|quarto|preço|reserva)\b"),
]


def detect_language(text: str) -> LanguageCode:
    """
    Return an ISO-639-1 language code for the given text.

    Strategy:
      1. Check non-Latin scripts first (most reliable — unique Unicode ranges).
      2. Check Latin-script keyword hints for French, German, Spanish, Portuguese.
      3. Default to 'en' if nothing else matches (English is the most common).

    This is intentionally lightweight — a production system would use langdetect
    or a dedicated ML model. The fallback to 'en' is safe for our use-case.
    """
    for code, pattern in _SCRIPT_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return code
    # Default assumption: English
    return "en"


def language_instruction(lang: LanguageCode) -> str:
    """
    Return a Claude instruction to reply in the detected language.

    If language is English (or unknown), no extra instruction is needed.
    """
    names: dict[LanguageCode, str] = {
        "hi": "Hindi",
        "fr": "French",
        "de": "German",
        "es": "Spanish",
        "pt": "Portuguese",
        "ru": "Russian",
        "ar": "Arabic",
    }
    if lang in names:
        return f"IMPORTANT: The guest wrote in {names[lang]}. Reply in {names[lang]}."
    return ""
