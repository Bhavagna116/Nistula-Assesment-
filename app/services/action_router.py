"""
action_router.py — Maps a confidence score and query type to a routing action.

Routing rules are intentionally simple and explicit. Every edge case is
documented here so it can be audited without reading other files.
"""

from app.models.response_models import ActionType, QueryType
from app.utils.logger import get_logger

logger = get_logger(__name__)

# Score thresholds
AUTO_SEND_THRESHOLD = 0.85
ESCALATE_THRESHOLD = 0.60

# Query types that must always be escalated, regardless of score
ALWAYS_ESCALATE: set[QueryType] = {"complaint"}


def decide_action(
    confidence_score: float,
    query_type: QueryType,
    has_refund_language: bool,
    has_abusive_language: bool,
) -> ActionType:
    """Determine the routing action for a drafted reply.

    Decision hierarchy (in priority order):
      1. Abusive/threatening language → escalate
      2. Refund demand → escalate
      3. Complaint query type → escalate
      4. confidence > 0.85 → auto_send
      5. confidence 0.60–0.85 → agent_review
      6. confidence < 0.60 → escalate

    Args:
        confidence_score:    Float in [0, 1].
        query_type:          Classified intent.
        has_refund_language: True if message contains refund keywords.
        has_abusive_language: True if message contains abusive/threat keywords.

    Returns:
        One of "auto_send" | "agent_review" | "escalate".
    """
    if has_abusive_language:
        logger.warning("Abusive/threatening language detected → escalating.")
        return "escalate"

    if has_refund_language:
        logger.warning("Refund language detected → escalating (AI never approves refunds).")
        return "escalate"

    if query_type in ALWAYS_ESCALATE:
        logger.info(f"Query type {query_type!r} always escalates.")
        return "escalate"

    if confidence_score > AUTO_SEND_THRESHOLD:
        action: ActionType = "auto_send"
    elif confidence_score >= ESCALATE_THRESHOLD:
        action = "agent_review"
    else:
        action = "escalate"

    logger.info(f"Action decision: {action} (score={confidence_score})")
    return action
