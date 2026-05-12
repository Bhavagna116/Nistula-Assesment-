"""
request_models.py — Pydantic v2 models for inbound webhook payloads.

Validation is intentionally strict: we'd rather reject bad data early
than pass corrupt payloads deeper into the pipeline.
"""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


# Supported inbound channels
SUPPORTED_SOURCES = Literal[
    "whatsapp", "booking_com", "airbnb", "instagram", "direct"
]


class WebhookMessageRequest(BaseModel):
    """
    Inbound guest message payload from any supported channel.

    All fields are required unless marked Optional.
    Timestamps must be ISO-8601 UTC.
    """

    source: SUPPORTED_SOURCES = Field(
        ...,
        description="The channel this message arrived from.",
        examples=["whatsapp", "airbnb"],
    )
    guest_name: str = Field(
        ...,
        min_length=1,
        max_length=120,
        description="Full name of the guest.",
        examples=["Rahul Sharma"],
    )
    message: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="The guest's raw message text.",
    )
    timestamp: datetime = Field(
        ...,
        description="ISO-8601 timestamp of the message (UTC preferred).",
    )
    booking_ref: Optional[str] = Field(
        default=None,
        max_length=50,
        pattern=r"^[A-Za-z0-9\-]+$",
        description="Optional booking reference (e.g. NIS-2024-0891).",
    )
    property_id: Optional[str] = Field(
        default=None,
        max_length=50,
        pattern=r"^[A-Za-z0-9\-]+$",
        description="Optional property identifier (e.g. villa-b1).",
    )

    @field_validator("message")
    @classmethod
    def message_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("message must not be blank or whitespace-only.")
        return v.strip()

    @field_validator("guest_name")
    @classmethod
    def guest_name_must_not_be_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("guest_name must not be blank.")
        return v.strip()

    model_config = {
        "json_schema_extra": {
            "example": {
                "source": "whatsapp",
                "guest_name": "Rahul Sharma",
                "message": "Is the villa available from April 20 to 24? What is the rate for 2 adults?",
                "timestamp": "2026-05-05T10:30:00Z",
                "booking_ref": "NIS-2024-0891",
                "property_id": "villa-b1",
            }
        }
    }
