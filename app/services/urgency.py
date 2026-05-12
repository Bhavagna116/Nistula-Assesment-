"""
urgency.py — Message urgency/priority scoring.

Goes beyond basic sentiment to rank how time-critical a message is.
This is fed into the response metadata so agents can triage queues efficiently.

Priority levels:
  P1 — critical  : Safety, medical, no basic amenities (water/power) at night
  P2 — high      : Complaints, refunds, strong negative sentiment
  P3 — medium    : Special requests, day-of check-in questions
  P4 — low       : Pre-sales enquiries, general questions
"""

import re
from typing import Literal

from app.models.response_models import QueryType, SentimentType
from app.utils.logger import get_logger

logger = get_logger(__name__)

PriorityLevel = Literal["P1_critical", "P2_high", "P3_medium", "P4_low"]

# Keywords that signal an immediate safety or comfort emergency
_EMERGENCY_PATTERNS = [
    r"\b(no water|no power|no electricity|gas leak|fire|flood|snake|scorpion|medical|ambulance|police|theft|robbery|locked out)\b",
    r"\b(not working).{0,30}\b(night|dark|cold|hot|emergency|baby|child|elderly|sick)\b",
    r"\b(3am|2am|4am|midnight|middle of the night)\b",
]

# Keywords that indicate high urgency but not immediate safety risk
_HIGH_URGENCY_PATTERNS = [
    r"\b(refund|compensation|chargeback|money back|lawsuit|sue|fraud|unacceptable|disgusting)\b",
    r"\b(check.?in|arrival).{0,20}\b(today|now|hour|minutes?)\b",
    r"\b(guests? arriving|family arriving|breakfast|urgent|asap|immediately)\b",
]


def score_urgency(
    message: str,
    query_type: QueryType,
    sentiment: SentimentType,
) -> tuple[PriorityLevel, float]:
    """
    Compute a priority level and a numeric urgency score (0.0–1.0).

    Returns:
        (priority_level, urgency_score)

    Algorithm:
      - Start at 0.2 (baseline — every message matters).
      - Emergency patterns add 0.8 (caps at 1.0 → P1).
      - High-urgency patterns add 0.5 (→ P2).
      - Complaint query type adds 0.35.
      - Negative sentiment adds 0.15.
      - Special request adds 0.1.
      - Pre-sales enquiries stay low.
    """
    lower = message.lower()
    score = 0.2

    for pattern in _EMERGENCY_PATTERNS:
        if re.search(pattern, lower):
            score += 0.8
            logger.debug(f"Emergency pattern matched: {pattern!r}")
            break  # one emergency signal is enough

    if score < 0.9:  # only check if not already critical
        for pattern in _HIGH_URGENCY_PATTERNS:
            if re.search(pattern, lower):
                score += 0.5
                logger.debug(f"High-urgency pattern matched: {pattern!r}")
                break

    if query_type == "complaint":
        score += 0.35

    if sentiment == "negative":
        score += 0.15

    if query_type == "special_request":
        score += 0.10

    score = round(min(score, 1.0), 2)

    if score >= 0.90:
        level: PriorityLevel = "P1_critical"
    elif score >= 0.65:
        level = "P2_high"
    elif score >= 0.40:
        level = "P3_medium"
    else:
        level = "P4_low"

    logger.info(f"Urgency: {level} ({score}) for query_type={query_type}")
    return level, score
