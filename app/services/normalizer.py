"""
normalizer.py — Converts a raw WebhookMessageRequest into a NormalizedMessage.

Normalization is a pure transformation — no side effects, no I/O.
This makes the function trivially testable and easy to reason about.
"""

from datetime import datetime, timezone

from app.models.request_models import WebhookMessageRequest
from app.models.response_models import NormalizedMessage, QueryType
from app.utils.helpers import generate_message_id, sanitize_message


def normalize(
    request: WebhookMessageRequest,
    query_type: QueryType,
) -> NormalizedMessage:
    """Transform a raw inbound payload into the canonical NormalizedMessage.

    Args:
        request:    The validated inbound payload.
        query_type: The classified intent (determined by classifier.py).

    Returns:
        A NormalizedMessage ready for downstream processing.
    """
    # Normalise timestamp to ISO-8601 UTC string
    ts = request.timestamp
    if ts.tzinfo is None:
        # Assume UTC if no timezone is provided
        ts = ts.replace(tzinfo=timezone.utc)
    timestamp_str = ts.isoformat()

    return NormalizedMessage(
        message_id=generate_message_id(),
        source=request.source,
        guest_name=request.guest_name.strip().title(),
        message_text=sanitize_message(request.message),
        timestamp=timestamp_str,
        booking_ref=request.booking_ref,
        property_id=request.property_id,
        query_type=query_type,
    )
