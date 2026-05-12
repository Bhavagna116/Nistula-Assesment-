"""
confidence.py — Confidence scoring and sentiment detection.

Scoring is rule-based and transparent — every modifier is documented.
This makes it auditable, tunable without retraining, and explainable
to non-technical stakeholders.
"""

import re
from typing import List

from app.models.response_models import QueryType, SentimentType
from app.utils.logger import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Base confidence scores by query type
# ---------------------------------------------------------------------------
BASE_SCORES: dict[QueryType, float] = {
    "post_sales_checkin": 0.95,   # FAQ — fully answerable from context
    "pre_sales_pricing": 0.90,
    "pre_sales_availability": 0.88,
    "general_enquiry": 0.82,
    "special_request": 0.72,
    "unknown": 0.65,              # Ambiguous requests
    "complaint": 0.40,
    # Refund is not a query_type but handled by helpers.contains_refund_language
}

# ---------------------------------------------------------------------------
# Sentiment keyword sets
# ---------------------------------------------------------------------------
POSITIVE_KEYWORDS = [
    "thank", "great", "wonderful", "love", "amazing", "perfect",
    "excellent", "happy", "pleased", "awesome",
]
NEGATIVE_KEYWORDS = [
    "worst", "terrible", "horrible", "awful", "angry", "furious",
    "disappointed", "unacceptable", "disgusting", "never again",
    "trash", "pathetic", "rubbish",
]


def detect_sentiment(message: str) -> SentimentType:
    """Return positive | neutral | negative based on keyword presence."""
    lower = message.lower()
    pos = sum(1 for kw in POSITIVE_KEYWORDS if kw in lower)
    neg = sum(1 for kw in NEGATIVE_KEYWORDS if kw in lower)

    if neg > pos:
        return "negative"
    if pos > neg:
        return "positive"
    return "neutral"


def calculate_confidence(
    query_type: QueryType,
    message: str,
    detected_intents: List[QueryType],
    sentiment: SentimentType,
    is_deterministic: bool,
) -> float:
    """Compute a confidence score for the drafted reply.

    Args:
        query_type:        Primary classified intent.
        message:           Raw guest message text.
        detected_intents:  All matched intents (multi-intent list).
        sentiment:         Detected sentiment label.
        is_deterministic:  True if the answer is fully contained in property context.

    Returns:
        A float in [0.0, 1.0].
    """
    score = BASE_SCORES.get(query_type, 0.65)
    adjustments: list[str] = []

    # Modifier 1: short messages are harder to interpret reliably
    if len(message.split()) < 5:
        score -= 0.07
        adjustments.append("-0.07 (very short message)")

    # Modifier 2: multiple intents increase ambiguity
    if len(detected_intents) > 1:
        score -= 0.05
        adjustments.append(f"-0.05 (multi-intent: {len(detected_intents)} intents)")

    # Modifier 3: negative sentiment → lower confidence
    if sentiment == "negative":
        score -= 0.08
        adjustments.append("-0.08 (negative sentiment)")

    # Modifier 4: complaint always takes a heavy hit
    if query_type == "complaint":
        adjustments.append("base already penalised (complaint)")

    # Modifier 5: deterministic answer in context boosts confidence
    if is_deterministic:
        score += 0.03
        adjustments.append("+0.03 (deterministic context match)")

    # Clamp to [0.0, 1.0]
    score = max(0.0, min(1.0, score))
    score = round(score, 2)

    logger.debug(
        f"Confidence for {query_type!r}: {score} | adjustments: {adjustments}"
    )
    return score


def is_deterministic_answer(query_type: QueryType, property_context: str) -> bool:
    """Heuristic: does the property context likely contain the answer?

    For availability/pricing/checkin we assume context is sufficient.
    Complaints and special requests always need human judgement.
    """
    auto_answerable = {
        "pre_sales_availability",
        "pre_sales_pricing",
        "post_sales_checkin",
        "general_enquiry",
    }
    return query_type in auto_answerable
