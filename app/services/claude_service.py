"""
claude_service.py — Async Claude API integration using the Anthropic SDK.

Design decisions:
  - All calls are async to keep FastAPI routes non-blocking.
  - Timeouts are enforced to prevent hung requests.
  - Fallback replies are returned on any API failure so guests always
    receive a response (even if it's a polite deferral).
  - The classification call uses a minimal prompt to keep token costs low.
  - Conversation history is passed for multi-turn context awareness.
  - Language hints allow Claude to reply in the guest's native language.
"""

import anthropic

from app.config import get_settings
from app.constants.property_context import get_property_context
from app.models.response_models import QueryType
from app.services.history import get_history
from app.utils.logger import get_logger

logger = get_logger(__name__)

# System prompt — shared across all guest-facing reply generations
SYSTEM_PROMPT = """You are a hospitality support assistant for Nistula Villas.
Your tone must be:
- warm and welcoming
- concise and professional
- operationally safe — never over-promise

Rules you must NEVER break:
- Never promise refunds or compensation.
- Never invent pricing not provided in the property context.
- Never invent availability not provided in the property context.
- If uncertain about any operational detail, politely defer to a human agent.
- Keep replies under 120 words unless the question genuinely requires more detail.
- Always address the guest by their first name.
- If the message is a complaint, express genuine empathy first, then action."""

FALLBACK_REPLY = (
    "Thank you for reaching out! Our team will review your message and "
    "get back to you as soon as possible. We appreciate your patience."
)


def _build_user_prompt(
    guest_name: str,
    source: str,
    query_type: str,
    message_text: str,
    property_id: str | None,
    language_hint: str = "",
) -> str:
    """Construct the user-turn prompt injected into the Claude API call."""
    context = get_property_context(property_id)
    lang_section = f"\n{language_hint}" if language_hint else ""
    return f"""Guest Name: {guest_name}
Source Channel: {source.replace('_', ' ').title()}
Query Type: {query_type.replace('_', ' ').title()}
{lang_section}
Guest Message:
{message_text}

Property Context:
{context}

Generate a concise, warm, guest-ready reply."""


async def generate_reply(
    guest_name: str,
    source: str,
    query_type: QueryType,
    message_text: str,
    property_id: str | None,
    booking_ref: str | None = None,
    language_hint: str = "",
) -> tuple[str, bool]:
    """Call Claude to draft a guest reply.

    Injects the last 4 conversation turns (if any) as multi-turn context
    so Claude can refer back to earlier parts of the conversation.

    Returns:
        (reply_text, ai_was_used)
        On failure: returns (FALLBACK_REPLY, False)
    """
    settings = get_settings()
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    user_prompt = _build_user_prompt(
        guest_name=guest_name,
        source=source,
        query_type=query_type,
        message_text=message_text,
        property_id=property_id,
        language_hint=language_hint,
    )

    # Build conversation history (last 4 turns, excluding current message)
    past_messages = get_history(booking_ref)
    messages: list[dict] = []

    # Strip the current inbound message from history (it was just added)
    if past_messages and past_messages[-1]["role"] == "user" and past_messages[-1]["content"] == message_text:
        past_messages = past_messages[:-1]

    for msg in past_messages:
        messages.append({"role": msg["role"], "content": msg["content"]})

    messages.append({"role": "user", "content": user_prompt})

    try:
        logger.info(f"Calling Claude for guest reply | query_type={query_type} | history_turns={len(messages)-1}")
        response = client.messages.create(
            model=settings.claude_model,
            max_tokens=300,
            system=SYSTEM_PROMPT,
            messages=messages,
            timeout=settings.claude_timeout,
        )
        reply = response.content[0].text.strip()
        logger.info("Claude reply generated successfully.")
        return reply, True

    except anthropic.APITimeoutError:
        logger.error("Claude API timeout — returning fallback reply.")
        return FALLBACK_REPLY, False

    except anthropic.APIConnectionError as exc:
        logger.error(f"Claude API connection error: {exc} — returning fallback reply.")
        return FALLBACK_REPLY, False

    except anthropic.APIStatusError as exc:
        logger.error(
            f"Claude API status error: HTTP {exc.status_code} — returning fallback reply."
        )
        return FALLBACK_REPLY, False

    except Exception as exc:
        logger.error(f"Unexpected Claude error: {exc} — returning fallback reply.")
        return FALLBACK_REPLY, False


async def classify_with_claude(message: str) -> QueryType:
    """Ask Claude to classify an ambiguous guest message.

    This is the Layer 2 fallback in classifier.py. The prompt is intentionally
    minimal to keep token usage low — we only need a single label back.

    Returns:
        One of the supported QueryType literals, defaulting to "general_enquiry".
    """
    settings = get_settings()
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    valid_types = (
        "pre_sales_availability | pre_sales_pricing | post_sales_checkin | "
        "special_request | complaint | general_enquiry | unknown"
    )

    prompt = (
        f"Classify the following guest message into exactly one of these categories:\n"
        f"{valid_types}\n\n"
        f"Respond with only the category label, nothing else.\n\n"
        f"Guest message: {message}"
    )

    try:
        response = client.messages.create(
            model=settings.claude_model,
            max_tokens=20,
            messages=[{"role": "user", "content": prompt}],
            timeout=settings.claude_timeout,
        )
        raw = response.content[0].text.strip().lower().replace(" ", "_")
        allowed: set[QueryType] = {
            "pre_sales_availability",
            "pre_sales_pricing",
            "post_sales_checkin",
            "special_request",
            "complaint",
            "general_enquiry",
            "unknown",
        }
        if raw in allowed:
            return raw  # type: ignore[return-value]
        logger.warning(f"Claude returned unexpected label {raw!r} — defaulting.")
        return "general_enquiry"

    except Exception as exc:
        logger.error(f"Claude classification call failed: {exc}")
        return "general_enquiry"
