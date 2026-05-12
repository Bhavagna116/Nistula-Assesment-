"""
analytics.py — Extra endpoints beyond the brief.

GET /conversations/{booking_ref}
  Return the in-memory conversation history for a booking_ref.
  Useful for agent dashboards to see what the AI has already said.

GET /stats
  Return a simple in-memory tally of messages processed this session
  broken down by query_type, action, and average confidence.
"""

from collections import defaultdict
from typing import Any

from fastapi import APIRouter, HTTPException, status

from app.services.history import get_history
from app.utils.logger import get_logger

router = APIRouter(prefix="/analytics", tags=["Analytics"])
logger = get_logger(__name__)

# ─── In-process stats store ──────────────────────────────────────────────────
# Resets on every server restart (intentional for this assessment scope).
_stats: dict[str, Any] = {
    "total_messages": 0,
    "by_query_type": defaultdict(int),
    "by_action": defaultdict(int),
    "confidence_sum": 0.0,
    "by_priority": defaultdict(int),
    "by_language": defaultdict(int),
}


def record_message(
    query_type: str,
    action: str,
    confidence: float,
    priority_level: str,
    language: str,
) -> None:
    """Called by the webhook route to record a processed message."""
    _stats["total_messages"] += 1
    _stats["by_query_type"][query_type] += 1
    _stats["by_action"][action] += 1
    _stats["confidence_sum"] += confidence
    _stats["by_priority"][priority_level] += 1
    _stats["by_language"][language] += 1


@router.get(
    "/conversations/{booking_ref}",
    summary="Retrieve conversation history",
    description="Returns the last 5 messages exchanged for a given booking reference.",
)
async def get_conversation(booking_ref: str):
    """Fetch in-memory conversation history for a booking_ref."""
    history = get_history(booking_ref)
    if not history:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No conversation found for booking_ref={booking_ref!r}.",
        )
    logger.info(f"Conversation history retrieved for {booking_ref!r}")
    return {
        "booking_ref": booking_ref,
        "message_count": len(history),
        "messages": history,
    }


@router.get(
    "/stats",
    summary="Session statistics",
    description="Returns aggregate stats for messages processed since server start.",
)
async def get_stats():
    """Aggregate stats for this server session."""
    total = _stats["total_messages"]
    avg_confidence = (
        round(_stats["confidence_sum"] / total, 3) if total > 0 else 0.0
    )
    logger.info(f"Stats endpoint called | total_messages={total}")
    return {
        "total_messages_processed": total,
        "average_confidence_score": avg_confidence,
        "breakdown_by_query_type": dict(_stats["by_query_type"]),
        "breakdown_by_action": dict(_stats["by_action"]),
        "breakdown_by_priority": dict(_stats["by_priority"]),
        "breakdown_by_language": dict(_stats["by_language"]),
    }
