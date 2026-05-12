"""
test_webhook.py — Integration tests for POST /webhook/message.

These tests use FastAPI's TestClient and mock the Claude service
so they run entirely offline without consuming API credits.

Run with: pytest tests/test_webhook.py -v
"""

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

# ---------------------------------------------------------------------------
# Load sample payloads
# ---------------------------------------------------------------------------
SAMPLES_PATH = Path(__file__).parent / "sample_payloads.json"
samples = json.loads(SAMPLES_PATH.read_text())

# Strip internal _scenario keys before sending
def clean(payload: dict) -> dict:
    return {k: v for k, v in payload.items() if not k.startswith("_") and v is not None}


# ---------------------------------------------------------------------------
# Helper — patch Claude so tests are offline
# ---------------------------------------------------------------------------
MOCK_REPLY = "Thank you for your message! Our team will assist you shortly."

def make_mock_reply():
    return AsyncMock(return_value=(MOCK_REPLY, True))


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

@patch("app.routes.webhook.generate_reply", new_callable=AsyncMock, return_value=(MOCK_REPLY, True))
def test_availability_enquiry(mock_reply):
    payload = clean(samples[0])
    response = client.post("/webhook/message", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["query_type"] == "pre_sales_availability"
    assert "message_id" in data
    assert "confidence_score" in data
    assert data["action"] in ("auto_send", "agent_review", "escalate")


@patch("app.routes.webhook.generate_reply", new_callable=AsyncMock, return_value=(MOCK_REPLY, True))
def test_pricing_enquiry(mock_reply):
    payload = clean(samples[1])
    response = client.post("/webhook/message", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["query_type"] == "pre_sales_pricing"


@patch("app.routes.webhook.generate_reply", new_callable=AsyncMock, return_value=(MOCK_REPLY, True))
def test_complaint_always_escalates(mock_reply):
    payload = clean(samples[2])
    response = client.post("/webhook/message", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["query_type"] == "complaint"
    assert data["action"] == "escalate"


@patch("app.routes.webhook.generate_reply", new_callable=AsyncMock, return_value=(MOCK_REPLY, True))
def test_special_request(mock_reply):
    payload = clean(samples[3])
    response = client.post("/webhook/message", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["query_type"] == "special_request"


@patch("app.routes.webhook.generate_reply", new_callable=AsyncMock, return_value=(MOCK_REPLY, True))
def test_general_enquiry(mock_reply):
    payload = clean(samples[4])
    response = client.post("/webhook/message", json=payload)
    assert response.status_code == 200


@patch("app.routes.webhook.generate_reply", new_callable=AsyncMock, return_value=(MOCK_REPLY, True))
def test_refund_demand_escalates(mock_reply):
    payload = clean(samples[5])
    response = client.post("/webhook/message", json=payload)
    assert response.status_code == 200
    assert response.json()["action"] == "escalate"


@patch("app.routes.webhook.generate_reply", new_callable=AsyncMock, return_value=(MOCK_REPLY, True))
def test_post_sales_checkin(mock_reply):
    payload = clean(samples[6])
    response = client.post("/webhook/message", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["query_type"] == "post_sales_checkin"


# ---------------------------------------------------------------------------
# Validation / error tests
# ---------------------------------------------------------------------------

def test_missing_required_fields():
    response = client.post("/webhook/message", json={"source": "whatsapp"})
    assert response.status_code == 422


def test_invalid_source():
    response = client.post(
        "/webhook/message",
        json={
            "source": "telegram",  # not in SUPPORTED_SOURCES
            "guest_name": "Test",
            "message": "Hello",
            "timestamp": "2026-05-05T10:00:00Z",
        },
    )
    assert response.status_code == 422


def test_empty_message():
    response = client.post(
        "/webhook/message",
        json={
            "source": "whatsapp",
            "guest_name": "Test",
            "message": "   ",  # blank
            "timestamp": "2026-05-05T10:00:00Z",
        },
    )
    assert response.status_code == 422


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_response_schema_shape():
    """All required response fields must be present."""
    with patch(
        "app.routes.webhook.generate_reply",
        new_callable=AsyncMock,
        return_value=(MOCK_REPLY, True),
    ):
        payload = clean(samples[0])
        data = client.post("/webhook/message", json=payload).json()
        for field in ("message_id", "query_type", "drafted_reply", "confidence_score", "action"):
            assert field in data, f"Missing field: {field}"
