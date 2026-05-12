"""
webhook.py — FastAPI router handling POST /webhook/message.

The route orchestrates the full processing pipeline:
  Validation → Safety → Classification → Normalization
  → Language Detection → AI Reply → Confidence → Urgency → Action

Each step is delegated to a focused service module.
"""

import time

from fastapi import APIRouter, Request, status, Depends

from app.models.request_models import WebhookMessageRequest
from app.models.response_models import WebhookMessageResponse
from app.services.classifier import classify_message, detect_all_intents
from app.services.claude_service import classify_with_claude, generate_reply
from app.services.confidence import (
    calculate_confidence,
    detect_sentiment,
    is_deterministic_answer,
)
from app.services.action_router import decide_action
from app.services.normalizer import normalize
from app.services.history import add_message
from app.services.language_detector import detect_language, language_instruction
from app.services.urgency import score_urgency
from app.routes.analytics import record_message
from app.utils.helpers import (
    contains_abusive_language,
    contains_refund_language,
    elapsed_ms,
)
from app.utils.logger import get_logger
from app.utils.rate_limit import rate_limit_dependency

router = APIRouter(prefix="/webhook", tags=["Webhook"])
logger = get_logger(__name__)


@router.post(
    "/message",
    response_model=WebhookMessageResponse,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(rate_limit_dependency)],
    summary="Process an inbound guest message",
    description=(
        "Accepts a guest message from any supported channel, classifies it, "
        "detects language + urgency, generates an AI-drafted reply via Claude, "
        "scores confidence, and routes the reply to the appropriate action."
    ),
)
async def process_message(
    payload: WebhookMessageRequest,
    request: Request,
) -> WebhookMessageResponse:
    """End-to-end guest message processing pipeline.

    Steps:
      1. Safety checks (refund / abusive language).
      2. Multi-intent detection + primary classification.
      3. Sentiment detection.
      4. Language detection (multilingual support).
      5. Normalize the payload.
      6. Generate AI reply (with conversation history context).
      7. Score confidence.
      8. Score urgency / priority.
      9. Route action.
      10. Return structured JSON response.
    """
    start = time.time()

    logger.info(
        f"Inbound message | source={payload.source} | "
        f"guest={payload.guest_name!r} | property={payload.property_id}"
    )

    # ── Step 1: Safety checks ────────────────────────────────────────────────
    has_refund = contains_refund_language(payload.message)
    has_abuse = contains_abusive_language(payload.message)
    if has_abuse:
        logger.warning(f"Abusive content detected from guest {payload.guest_name!r}")

    # ── Step 2: Classification ───────────────────────────────────────────────
    detected_intents = detect_all_intents(payload.message)
    query_type, used_ai_for_classification = await classify_message(
        message=payload.message,
        claude_classify_fn=classify_with_claude,
    )
    logger.info(
        f"Classification: {query_type} (ai={used_ai_for_classification}) | "
        f"all intents={detected_intents}"
    )

    # ── Step 3: Sentiment ────────────────────────────────────────────────────
    sentiment = detect_sentiment(payload.message)
    logger.info(f"Sentiment: {sentiment}")

    # ── Step 4: Language detection (EXTRA) ───────────────────────────────────
    lang_code = detect_language(payload.message)
    lang_hint = language_instruction(lang_code)
    logger.info(f"Detected language: {lang_code}")

    # ── Step 5: Normalize ────────────────────────────────────────────────────
    normalized = normalize(request=payload, query_type=query_type)
    message_id = normalized.message_id

    # ── Step 6: AI Reply ─────────────────────────────────────────────────────
    add_message(payload.booking_ref, "user", payload.message)

    drafted_reply, ai_used = await generate_reply(
        guest_name=normalized.guest_name,
        source=normalized.source,
        query_type=query_type,
        message_text=normalized.message_text,
        property_id=normalized.property_id,
        booking_ref=payload.booking_ref,
        language_hint=lang_hint,
    )

    if ai_used:
        add_message(payload.booking_ref, "assistant", drafted_reply)

    # ── Step 7: Confidence scoring ───────────────────────────────────────────
    deterministic = is_deterministic_answer(query_type, "")
    confidence = calculate_confidence(
        query_type=query_type,
        message=payload.message,
        detected_intents=detected_intents,
        sentiment=sentiment,
        is_deterministic=deterministic,
    )
    logger.info(f"Confidence score: {confidence}")

    # ── Step 8: Urgency scoring (EXTRA) ─────────────────────────────────────
    priority_level, urgency_score = score_urgency(
        message=payload.message,
        query_type=query_type,
        sentiment=sentiment,
    )

    # ── Step 9: Action routing ───────────────────────────────────────────────
    action = decide_action(
        confidence_score=confidence,
        query_type=query_type,
        has_refund_language=has_refund,
        has_abusive_language=has_abuse,
    )

    # ── Step 10: Response ────────────────────────────────────────────────────
    latency = elapsed_ms(start, time.time())
    logger.info(
        f"Request completed | message_id={message_id} | action={action} | "
        f"priority={priority_level} | lang={lang_code} | latency={latency}ms"
    )

    # Record session stats
    record_message(
        query_type=query_type,
        action=action,
        confidence=confidence,
        priority_level=priority_level,
        language=lang_code,
    )

    return WebhookMessageResponse(
        message_id=message_id,
        query_type=query_type,
        drafted_reply=drafted_reply,
        confidence_score=confidence,
        action=action,
        sentiment=sentiment,
        detected_intents=detected_intents,
        ai_used=ai_used,
        priority_level=priority_level,
        urgency_score=urgency_score,
        detected_language=lang_code,
    )
