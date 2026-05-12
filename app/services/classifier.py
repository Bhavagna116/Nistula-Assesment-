"""
classifier.py — Hybrid query classification: keyword-first, Claude fallback.

Layer 1 (deterministic): Regex/keyword patterns cover ~80% of messages.
Layer 2 (AI): For ambiguous messages, Claude classifies the intent.

This separation keeps costs low and latency fast for common cases.
"""

import re
from typing import List, Tuple

from app.models.response_models import QueryType
from app.utils.logger import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Keyword pattern registry
# Each entry: (query_type, [regex patterns])
# Evaluated in order — first match wins.
# ---------------------------------------------------------------------------
KEYWORD_RULES: List[Tuple[QueryType, List[str]]] = [
    (
        "complaint",
        [
            r"\b(not working|broken|dirty|smell|noise|complaint|issue|problem|bug)\b",
            r"\b(ac|air.?condit|pool|wifi|water|electricity)\b.*\b(not|no|broken|dirty)\b",
            r"\b(terrible|horrible|awful|worst|unacceptable|disgusting)\b",
        ],
    ),
    (
        "pre_sales_availability",
        [
            r"\bavailabl",           # 'available', 'availability'
            r"\b(free|vacant|dates?)\b",
            r"from\s+\w+\s+\d+\s+to\s+[\w\d]+",  # "from April 20 to 24"
            r"\b(book|booking)\b",   # 'book the villa', 'booking enquiry'
        ],
    ),
    (
        "pre_sales_pricing",
        [
            r"\b(rate|price|cost|charge|fee|tariff|how much|per night|pricing)\b",
        ],
    ),
    (
        "post_sales_checkin",
        [
            r"\b(check.?in|check.?out|arrival|departure|wifi|wi-fi|password|key|directions?|address)\b",
        ],
    ),
    (
        "special_request",
        [
            r"\b(airport|transfer|pickup|early check|late check|extra bed|cot|baby|birthday|decoration|chef|cook|diet|vegan|allerg)\b",
        ],
    ),
    (
        "general_enquiry",
        [
            r"\b(park(ing)?|pets?|dogs?|cats?|smoking|cigarette|gym|spa|beach|distance|nearby|restaurant|shop)\b",
        ],
    ),
]


def _match_keyword(message: str) -> QueryType | None:
    """Run keyword patterns against the message.

    Returns the first matched QueryType or None if ambiguous.
    """
    lower = message.lower()
    for query_type, patterns in KEYWORD_RULES:
        for pattern in patterns:
            if re.search(pattern, lower):
                logger.debug(
                    f"Keyword match: {query_type!r} via pattern {pattern!r}"
                )
                return query_type
    return None


def detect_all_intents(message: str) -> List[QueryType]:
    """Return all matched intents (multi-intent detection).

    A message like "Is it available and what is the price?" will return
    ["pre_sales_availability", "pre_sales_pricing"].
    """
    lower = message.lower()
    found: List[QueryType] = []
    seen = set()
    for query_type, patterns in KEYWORD_RULES:
        for pattern in patterns:
            if re.search(pattern, lower) and query_type not in seen:
                found.append(query_type)
                seen.add(query_type)
                break
    return found


async def classify_message(
    message: str,
    claude_classify_fn,  # async callable: (message: str) -> QueryType
) -> Tuple[QueryType, bool]:
    """Classify the message using a two-layer strategy.

    Returns:
        (query_type, used_ai) — the classified type and whether Claude was used.

    The `claude_classify_fn` is injected so the classifier stays testable
    without a real Claude API connection.
    """
    # Layer 1: deterministic keyword check
    keyword_result = _match_keyword(message)
    if keyword_result:
        logger.info(f"Classification (keyword): {keyword_result}")
        return keyword_result, False

    # Layer 2: Claude fallback for ambiguous messages
    logger.info("Ambiguous message — delegating classification to Claude.")
    try:
        ai_result: QueryType = await claude_classify_fn(message)
        logger.info(f"Classification (AI): {ai_result}")
        return ai_result, True
    except Exception as exc:
        logger.error(f"Claude classification failed: {exc}. Falling back to 'general_enquiry'.")
        return "general_enquiry", False
