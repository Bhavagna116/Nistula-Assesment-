# Architecture — Nistula Guest Messaging API

## Overview

The API is a single-process FastAPI application. There are no microservices, no message queues, and no external state (except the Claude API call). This is intentional: simplicity reduces operational overhead and makes the system easy to reason about, debug, and extend.

---

## Request Lifecycle

```
Guest (WhatsApp / Airbnb / etc.)
          │
          ▼
  POST /webhook/message
          │
          ▼
  ┌─────────────────────┐
  │   Pydantic v2       │  ← Validates source, guest_name, message, timestamp
  │   Validation Layer  │    Returns 422 on schema violations
  └─────────┬───────────┘
            │
            ▼
  ┌─────────────────────┐
  │   Safety Checks     │  ← Detect refund language, abusive content
  │   (helpers.py)      │    Flags set; routing uses them later
  └─────────┬───────────┘
            │
            ▼
  ┌─────────────────────────────────────┐
  │   Classification (classifier.py)    │
  │                                     │
  │   Layer 1: Keyword/regex patterns   │  → fast, free, ~80% coverage
  │   Layer 2: Claude API (if ambiguous)│  → accurate, slower, costs tokens
  └─────────┬───────────────────────────┘
            │
            ▼
  ┌─────────────────────┐
  │   Normalization     │  ← Generates UUID, normalises timestamp, title-cases name
  │   (normalizer.py)   │
  └─────────┬───────────┘
            │
            ▼
  ┌─────────────────────────────────────┐
  │   Claude Reply Generation           │
  │   (claude_service.py)               │
  │                                     │
  │   System prompt: hospitality role   │
  │   User prompt: guest context +      │
  │               property fact-sheet   │
  │   Fallback: polite deferral message │  ← on timeout / API error
  └─────────┬───────────────────────────┘
            │
            ▼
  ┌─────────────────────────────────────┐
  │   Confidence Scoring                │
  │   (confidence.py)                   │
  │                                     │
  │   Base score by query_type          │
  │   Modifiers:                        │
  │     -0.07 short message             │
  │     -0.05 multi-intent              │
  │     -0.08 negative sentiment        │
  │     +0.03 deterministic context     │
  └─────────┬───────────────────────────┘
            │
            ▼
  ┌─────────────────────────────────────┐
  │   Action Routing                    │
  │   (action_router.py)                │
  │                                     │
  │   Abusive language  → escalate      │
  │   Refund language   → escalate      │
  │   complaint type    → escalate      │
  │   score > 0.85      → auto_send     │
  │   score 0.60–0.85   → agent_review  │
  │   score < 0.60      → escalate      │
  └─────────┬───────────────────────────┘
            │
            ▼
  ┌─────────────────────┐
  │   JSON Response     │  ← message_id, query_type, drafted_reply,
  └─────────────────────┘     confidence_score, action, sentiment, ai_used
```

---

## Module Responsibilities

| Module | Responsibility |
|---|---|
| `main.py` | App factory, middleware, health check |
| `config.py` | Typed settings via pydantic-settings |
| `routes/webhook.py` | Route handler — orchestrates the pipeline |
| `services/classifier.py` | Keyword + Claude hybrid classification |
| `services/normalizer.py` | Raw payload → canonical schema |
| `services/claude_service.py` | Claude API calls, prompts, fallback |
| `services/confidence.py` | Scoring + sentiment detection |
| `services/action_router.py` | Routing decision with safety overrides |
| `models/request_models.py` | Pydantic v2 input validation |
| `models/response_models.py` | Typed output schemas |
| `constants/property_context.py` | Property fact-sheet injected into prompts |
| `utils/logger.py` | Structured JSON logging |
| `utils/helpers.py` | Pure utility functions |

---

## Deliberate Design Choices

### Why keyword classification first?
Cost and latency. A regex match takes microseconds and zero API cost. The vast majority of guest messages fit recognisable patterns. Claude is reserved for genuinely ambiguous edge cases.

### Why a fallback reply on Claude failure?
Guests must always receive a response. An HTTP 503 bubbling up to the channel would create a silent failure and a frustrated guest. The fallback is a polite deferral that a human agent can follow up on.

### Why not async Claude calls?
The Anthropic Python SDK `0.28+` supports async but the synchronous call is simpler and FastAPI handles concurrency at the worker level. Moving to `async_anthropic` is a one-line change if needed.

### Why separate `ai_interactions` table?
Keeping AI metadata separate from messages means analytics queries (average confidence by query type, AI failure rate, agent edit rate) can run without touching the message text, which may be PII-sensitive.

---

## Future Architecture Considerations

- **Message queue**: Replace the synchronous Claude call with an async job (Celery + Redis) so the webhook endpoint returns immediately and processing happens in the background.
- **Database integration**: Replace in-memory UUID generation with real PostgreSQL writes using `asyncpg` or SQLAlchemy async.
- **Rate limiting**: Redis-backed sliding window per channel + API key.
- **Conversation context**: Pass the last N messages as history to Claude for multi-turn awareness.
- **Property context from DB**: Fetch the property fact-sheet from the database instead of hardcoding it.
