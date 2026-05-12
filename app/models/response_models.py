"""
response_models.py — Pydantic v2 models for structured API responses.
"""

from typing import List, Literal, Optional

from pydantic import BaseModel, Field


# Possible query classification types
QueryType = Literal[
    "pre_sales_availability",
    "pre_sales_pricing",
    "post_sales_checkin",
    "special_request",
    "complaint",
    "general_enquiry",
    "unknown",
]

# Possible action routing outcomes
ActionType = Literal["auto_send", "agent_review", "escalate"]

# Sentiment values
SentimentType = Literal["positive", "neutral", "negative"]


class NormalizedMessage(BaseModel):
    """Internal normalized representation of every inbound message."""

    message_id: str = Field(..., description="Generated UUID for this message.")
    source: str
    guest_name: str
    message_text: str
    timestamp: str
    booking_ref: Optional[str] = None
    property_id: Optional[str] = None
    query_type: QueryType


class WebhookMessageResponse(BaseModel):
    """
    Structured response returned by POST /webhook/message.

    Includes the AI-drafted reply, classification metadata, and routing action.
    """

    message_id: str = Field(..., description="UUID matching the inbound message.")
    query_type: QueryType = Field(..., description="Classified intent of the message.")
    drafted_reply: str = Field(..., description="AI-generated guest-ready reply.")
    confidence_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Score between 0 and 1 reflecting reply reliability.",
    )
    action: ActionType = Field(
        ..., description="Routing decision: auto_send | agent_review | escalate"
    )
    sentiment: SentimentType = Field(
        default="neutral", description="Detected sentiment of the guest message."
    )
    detected_intents: List[str] = Field(
        default_factory=list,
        description="All intents detected in the message (multi-intent support).",
    )
    ai_used: bool = Field(
        default=True, description="Whether Claude was used to generate the reply."
    )
    # ── Beyond the brief ─────────────────────────────────────────────────────
    priority_level: str = Field(
        default="P4_low",
        description="Urgency priority: P1_critical | P2_high | P3_medium | P4_low",
    )
    urgency_score: float = Field(
        default=0.2,
        ge=0.0,
        le=1.0,
        description="Numeric urgency score (0.0–1.0). P1 ≥ 0.90, P2 ≥ 0.65.",
    )
    detected_language: str = Field(
        default="en",
        description="ISO-639-1 language code detected in guest message.",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "message_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
                "query_type": "pre_sales_availability",
                "drafted_reply": (
                    "Hi Rahul! Great news — Villa B1 is available from April 20–24. "
                    "Feel free to reach out if you'd like to proceed with a booking!"
                ),
                "confidence_score": 0.91,
                "action": "auto_send",
                "sentiment": "positive",
                "detected_intents": ["pre_sales_availability", "pre_sales_pricing"],
                "ai_used": True,
                "priority_level": "P4_low",
                "urgency_score": 0.2,
                "detected_language": "en",
            }
        }
    }


class HealthResponse(BaseModel):
    """Response model for GET /health."""

    status: Literal["healthy"] = "healthy"
    version: str
