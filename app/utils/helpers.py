"""
helpers.py — Small, pure utility functions shared across the app.

Kept deliberately minimal — helpers should be stateless and side-effect-free.
"""

import re
import uuid
from datetime import datetime, timezone


def generate_message_id() -> str:
    """Return a new UUID4 string to uniquely identify a processed message."""
    return str(uuid.uuid4())


def utc_now_iso() -> str:
    """Return the current UTC time as an ISO-8601 string."""
    return datetime.now(tz=timezone.utc).isoformat()


def sanitize_message(text: str) -> str:
    """Strip leading/trailing whitespace and collapse internal newlines.

    This is a light sanitisation pass — not a security scrub.
    Do not use to prevent injection; rely on Pydantic validation for that.
    """
    text = text.strip()
    # Collapse 3+ consecutive newlines to 2 (preserve paragraph breaks)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text


def contains_refund_language(text: str) -> bool:
    """Return True if the message contains refund-related keywords.

    Used to force escalation regardless of confidence score.
    """
    patterns = [
        r"\brefund\b",
        r"\bcompensation\b",
        r"\bmoney back\b",
        r"\bchargeback\b",
        r"\bcancel.*refund\b",
    ]
    lower = text.lower()
    return any(re.search(p, lower) for p in patterns)


def contains_abusive_language(text: str) -> bool:
    """Return True if the message contains threatening or abusive language.

    Very conservative list — real systems would use a more robust classifier.
    """
    abuse_keywords = [
        "lawsuit",
        "sue you",
        "police",
        "fraud",
        "scam",
        "threatening",
        "abuse",
    ]
    lower = text.lower()
    return any(kw in lower for kw in abuse_keywords)


def elapsed_ms(start: float, end: float) -> int:
    """Return elapsed time in milliseconds given two time.time() values."""
    return int((end - start) * 1000)
