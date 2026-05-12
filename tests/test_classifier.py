"""
test_classifier.py — Unit tests for the hybrid classification service.

These tests use a mock Claude function so they run offline with no API costs.
Run with: pytest tests/test_classifier.py -v
"""

import asyncio
import pytest

from app.services.classifier import classify_message, detect_all_intents


# Mock Claude classify function — always returns "general_enquiry"
async def mock_claude_classify(message: str) -> str:
    return "general_enquiry"


# ---------------------------------------------------------------------------
# detect_all_intents
# ---------------------------------------------------------------------------

def test_detect_single_intent_availability():
    intents = detect_all_intents("Is the villa available from April 20 to 24?")
    assert "pre_sales_availability" in intents


def test_detect_multi_intent_availability_and_pricing():
    msg = "Is the villa available and what is the rate for 2 adults?"
    intents = detect_all_intents(msg)
    assert "pre_sales_availability" in intents
    assert "pre_sales_pricing" in intents


def test_detect_complaint_intent():
    intents = detect_all_intents("The AC is not working, this is terrible!")
    assert "complaint" in intents


def test_detect_no_intents_short_message():
    """Very short, vague messages may produce an empty intents list."""
    intents = detect_all_intents("Hello")
    # May be empty — that's acceptable; classifier falls back to Claude
    assert isinstance(intents, list)


# ---------------------------------------------------------------------------
# classify_message (keyword layer)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_classify_availability():
    qt, used_ai = await classify_message(
        "Is the villa available in June?", mock_claude_classify
    )
    assert qt == "pre_sales_availability"
    assert used_ai is False


@pytest.mark.asyncio
async def test_classify_pricing():
    qt, used_ai = await classify_message(
        "What is the nightly rate for 3 guests?", mock_claude_classify
    )
    assert qt == "pre_sales_pricing"
    assert used_ai is False


@pytest.mark.asyncio
async def test_classify_complaint():
    qt, used_ai = await classify_message(
        "The pool is dirty and smells awful.", mock_claude_classify
    )
    assert qt == "complaint"
    assert used_ai is False


@pytest.mark.asyncio
async def test_classify_special_request():
    qt, used_ai = await classify_message(
        "Can you arrange an airport transfer for us?", mock_claude_classify
    )
    assert qt == "special_request"
    assert used_ai is False


@pytest.mark.asyncio
async def test_classify_general_enquiry():
    qt, used_ai = await classify_message(
        "Are pets allowed at the villa?", mock_claude_classify
    )
    assert qt == "general_enquiry"
    assert used_ai is False


@pytest.mark.asyncio
async def test_classify_ambiguous_uses_ai():
    """An unrecognised message should delegate to Claude mock."""
    qt, used_ai = await classify_message(
        "Mjolnir protocol Zeta-7?", mock_claude_classify
    )
    # Mock returns "general_enquiry"
    assert qt == "general_enquiry"
    assert used_ai is True


@pytest.mark.asyncio
async def test_classify_post_sales_checkin():
    qt, used_ai = await classify_message(
        "What time is check-in and what is the WiFi password?", mock_claude_classify
    )
    assert qt == "post_sales_checkin"
    assert used_ai is False
