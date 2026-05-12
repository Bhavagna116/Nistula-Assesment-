# Nistula Guest Messaging Platform

> **Nistula Summer Internship 2026 — Technical Assessment Submission**

An AI-powered, production-ready guest messaging backend for Nistula Villas. The system accepts inbound messages from any channel, classifies intent, detects language and urgency, drafts a context-aware reply via Claude, scores confidence, and autonomously routes to the correct action.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Architecture](#2-architecture)
3. [Extra Features Beyond the Brief](#3-extra-features-beyond-the-brief)
4. [Tech Stack](#4-tech-stack)
5. [Project Structure](#5-project-structure)
6. [Setup & Running](#6-setup--running)
7. [Environment Variables](#7-environment-variables)
8. [API Reference](#8-api-reference)
9. [Sample Requests & Responses](#9-sample-requests--responses)
10. [Confidence Scoring Logic](#10-confidence-scoring-logic)
11. [Urgency & Priority Scoring](#11-urgency--priority-scoring)
12. [AI Safety Rules](#12-ai-safety-rules)
13. [Testing](#13-testing)
14. [Database Schema](#14-database-schema)
15. [Assumptions & Tradeoffs](#15-assumptions--tradeoffs)

---

## 1. Project Overview

Nistula Villas receives guest messages from WhatsApp, Airbnb, Booking.com, Instagram DMs, and direct enquiries. This backend is the unified brain:

- Accepts and validates any channel's payload via strict Pydantic v2 schemas
- Normalizes it into a canonical `NormalizedMessage` with a UUID
- Classifies intent using a **two-layer hybrid system** (keyword-first → Claude fallback)
- Detects **language** and **urgency** independently
- Generates a **context-aware, guest-ready reply** via Claude Sonnet with full property facts
- Passes the **last 5 conversation turns** to Claude for multi-turn awareness
- Scores **confidence** and **urgency** using transparent, auditable rules
- Routes to `auto_send`, `agent_review`, or `escalate`
- Logs everything as structured JSON

---

## 2. Architecture

```
Inbound Webhook Request (POST /webhook/message)
        │
        ▼
Pydantic v2 Validation (400/422 on bad input)
        │
        ▼
IP-Based Rate Limiting (429 on breach)
        │
        ▼
Safety Pre-checks
  ├── Refund language? → force escalate
  └── Abusive language? → force escalate
        │
        ▼
Hybrid Classification
  ├── Layer 1: Keyword/regex (fast, free, ~80% of messages)
  └── Layer 2: Claude API (ambiguous messages only)
        │
        ▼
Sentiment Detection
        │
        ▼
Language Detection (NEW)
  └── Hindi, Arabic, French, Russian, Spanish, Portuguese → replies in-language
        │
        ▼
Message Normalization (UUID, canonical schema)
        │
        ▼
Conversation History Lookup (last 5 turns for booking_ref)
        │
        ▼
Claude Reply Generation
  ├── System prompt: Villa B1 property context + safety rules
  ├── Multi-turn messages array (history + current)
  ├── Language hint: "Reply in Hindi" if detected
  └── Fallback: polite deferral if Claude fails
        │
        ▼
Confidence Scoring (base score + rule-based modifiers)
        │
        ▼
Urgency/Priority Scoring (NEW)
  ├── P1_critical: safety emergencies, no basic amenities at night
  ├── P2_high: complaints, refunds, strong negative sentiment
  ├── P3_medium: special requests, day-of check-in
  └── P4_low: pre-sales enquiries
        │
        ▼
Action Routing
  ├── > 0.85  → auto_send
  ├── 0.60–0.85 → agent_review
  └── < 0.60 or complaint/refund/abuse → escalate
        │
        ▼
Stats Recording (/analytics/stats)
        │
        ▼
Structured JSON Response
```

---

## 3. Extra Features Beyond the Brief

| Feature | What it does | Why it adds value |
|---|---|---|
| **Language Detection** | Detects Hindi, Arabic, Russian, French, Spanish, Portuguese using Unicode/keyword heuristics | Claude replies in the guest's language — huge UX win for international guests |
| **Urgency/Priority Scoring** | P1–P4 priority levels based on safety patterns, complaint type, and time | Agents can triage their queue without reading every message |
| **Conversation History** | Last 5 turns per `booking_ref` passed to Claude | Claude knows context — no repeated questions, pronoun-aware replies |
| **Analytics Endpoints** | `/analytics/stats` + `/analytics/conversations/{ref}` | Agent dashboards can display session KPIs and conversation threads |
| **In-Memory LRU Cache** | Property contexts cached with `functools.lru_cache` | Simulates fast DB reads; zero I/O on repeat lookups |
| **IP Rate Limiting** | 100 requests/min per IP before 429 | Prevents LLM API cost attacks and webhook abuse |
| **Dockerfile** | Single-command containerized deployment | Fully portable; runs identically on any machine or cloud |
| **Comprehensive schema.sql** | Soft deletes, audit triggers, TSVECTOR search, RLS policy docs | Production-ready database from day one |

---

## 4. Tech Stack

| Component | Library |
|---|---|
| Web framework | FastAPI |
| ASGI server | Uvicorn |
| Validation | Pydantic v2 + pydantic-settings |
| AI | Anthropic Claude (`claude-sonnet-4-20250514`) |
| Logging | stdlib logging with JSON formatter |
| HTTP client | httpx (available for async needs) |
| Environment | python-dotenv |
| Testing | pytest + pytest-asyncio |
| Python | 3.10+ |

---

## 5. Project Structure

```
nistula/
├── app/
│   ├── main.py                    # FastAPI app factory
│   ├── config.py                  # Pydantic settings
│   ├── constants/
│   │   └── property_context.py    # Villa B1 fact-sheet (LRU cached)
│   ├── models/
│   │   ├── request_models.py      # Inbound payload validation
│   │   └── response_models.py     # Outbound response schema
│   ├── routes/
│   │   ├── webhook.py             # POST /webhook/message pipeline
│   │   └── analytics.py          # GET /analytics/* endpoints (EXTRA)
│   ├── services/
│   │   ├── classifier.py          # Two-layer hybrid classification
│   │   ├── claude_service.py      # Claude API integration
│   │   ├── confidence.py          # Confidence scoring engine
│   │   ├── action_router.py       # Routing decision logic
│   │   ├── normalizer.py          # Payload → NormalizedMessage
│   │   ├── history.py             # Conversation memory store
│   │   ├── language_detector.py   # Multilingual detection (EXTRA)
│   │   └── urgency.py             # Priority scoring P1–P4 (EXTRA)
│   └── utils/
│       ├── helpers.py             # UUID, sanitize, refund/abuse checks
│       ├── logger.py              # JSON structured logging
│       └── rate_limit.py          # IP rate limiter
├── tests/
│   ├── test_classifier.py         # 11 unit tests (all offline)
│   └── test_webhook.py            # 12 integration tests (Claude mocked)
├── run_test.py                    # Live integration demo script
├── schema.sql                     # Full PostgreSQL schema
├── thinking.md                    # Part 3 scenario answers
├── requirements.txt
├── .env.example
├── Dockerfile
└── README.md
```

---

## 6. Setup & Running

### Prerequisites
- Python 3.10+  
- An Anthropic API key ([console.anthropic.com](https://console.anthropic.com))

### Local Setup (Native)

```bash
# 1. Clone
git clone https://github.com/YOUR_USERNAME/nistula-technical-assessment
cd nistula-technical-assessment

# 2. Virtual environment
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env — set ANTHROPIC_API_KEY to your real key

# 5. Start server
uvicorn app.main:app --reload
```

### Docker

```bash
docker build -t nistula-api .
docker run -p 8000:8000 --env-file .env nistula-api
```

### Run the Live Integration Test

In a second terminal (with the server running):

```bash
python run_test.py
```

---

## 7. Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `ANTHROPIC_API_KEY` | ✅ | — | Your Anthropic API key |
| `CLAUDE_MODEL` | No | `claude-sonnet-4-20250514` | Claude model identifier |
| `APP_NAME` | No | `Nistula Guest Messaging API` | Display name |
| `APP_VERSION` | No | `1.0.0` | Version string |
| `DEBUG` | No | `false` | Enable debug logging |
| `CLAUDE_TIMEOUT` | No | `30` | Claude API timeout (seconds) |

> ⚠️ **Never commit your actual API key. `.env` is in `.gitignore`.**

---

## 8. API Reference

### `POST /webhook/message`

Process an inbound guest message end-to-end.

**Request Body:**
```json
{
  "source": "whatsapp",
  "guest_name": "Rahul Sharma",
  "message": "Is the villa available from April 20 to 24?",
  "timestamp": "2026-05-05T10:30:00Z",
  "booking_ref": "NIS-2024-0891",
  "property_id": "villa-b1"
}
```

**Response:**
```json
{
  "message_id": "uuid",
  "query_type": "pre_sales_availability",
  "drafted_reply": "Hi Rahul! Great news...",
  "confidence_score": 0.86,
  "action": "auto_send",
  "sentiment": "neutral",
  "detected_intents": ["pre_sales_availability"],
  "ai_used": true,
  "priority_level": "P4_low",
  "urgency_score": 0.2,
  "detected_language": "en"
}
```

### `GET /analytics/conversations/{booking_ref}`
Returns the last 5 messages stored for a booking reference.

### `GET /analytics/stats`
Returns aggregate session stats: totals, avg confidence, breakdown by action/type/priority/language.

### `GET /health`
Returns `{"status": "healthy", "version": "1.0.0"}`.

---

## 9. Sample Requests & Responses

### POST-Sales Check-In (auto_send, confidence 0.98)
```bash
curl -X POST http://localhost:8000/webhook/message \
  -H "Content-Type: application/json" \
  -d '{"source":"whatsapp","guest_name":"Sara Lee","message":"WiFi password and check-in time?","timestamp":"2026-05-10T10:00:00Z","booking_ref":"NIS-2024-0950","property_id":"villa-b1"}'
```

### 3am Emergency (P1_critical, escalate)
```bash
curl -X POST http://localhost:8000/webhook/message \
  -H "Content-Type: application/json" \
  -d '{"source":"whatsapp","guest_name":"Priya Mehta","message":"No hot water and guests arriving in 4 hours. I want a refund.","timestamp":"2026-05-10T03:00:00Z","booking_ref":"NIS-2024-1042","property_id":"villa-b1"}'
```

---

## 10. Confidence Scoring Logic

Confidence represents how safely the AI reply can be sent without human review.

### Base Scores by Query Type

| Query Type | Base | Rationale |
|---|---|---|
| `post_sales_checkin` | 0.95 | Pure FAQ — fully answerable from property context |
| `pre_sales_pricing` | 0.90 | Deterministic rates in context |
| `pre_sales_availability` | 0.88 | Availability stated in context |
| `general_enquiry` | 0.82 | Usually answerable or safely deferable |
| `special_request` | 0.72 | Needs operational coordination |
| `unknown` | 0.65 | Ambiguous — agent should verify |
| `complaint` | 0.40 | Always needs human empathy + action |

### Modifiers

| Condition | Δ Score |
|---|---|
| Message < 5 words | −0.07 |
| Multiple intents detected | −0.05 |
| Negative sentiment | −0.08 |
| Answer deterministic from context | +0.03 |

### Action Thresholds

| Score | Action |
|---|---|
| > 0.85 | `auto_send` |
| 0.60–0.85 | `agent_review` |
| < 0.60 | `escalate` |

---

## 11. Urgency & Priority Scoring

Goes beyond confidence to answer "**how fast does a human need to see this?**"

| Level | Score Range | Triggers |
|---|---|---|
| P1_critical | ≥ 0.90 | No water/power/gas leak/medical at night, "3am", "baby", "locked out" |
| P2_high | ≥ 0.65 | Refunds, complaints, strong negative sentiment |
| P3_medium | ≥ 0.40 | Special requests, same-day arrival questions |
| P4_low | < 0.40 | Pre-sales enquiries, general questions |

---

## 12. AI Safety Rules

These are **hardcoded** and cannot be overridden by any confidence score:

| Situation | Behaviour |
|---|---|
| Refund language detected | Always `escalate` — AI never approves refunds |
| Abusive / threatening language | Always `escalate` |
| `complaint` query type | Always `escalate` |
| Claude API failure | Return polite fallback reply, route to `agent_review` |

---

## 13. Testing

```bash
# All 23 tests (offline — Claude mocked)
pytest tests/ -v

# With coverage
pytest tests/ --cov=app --cov-report=term-missing

# Live integration demo (server must be running)
python run_test.py
```

---

## 14. Database Schema

See `schema.sql` for the full PostgreSQL schema including:
- `guests` + `guest_channels` (cross-channel identity deduplication)
- `properties`, `reservations`, `conversations`, `messages`
- `ai_interactions` (confidence, model, tokens, routing)
- `agent_actions` (approvals, edits, escalations)
- `audit_logs` (trigger-based JSON change history)
- TSVECTOR full-text search on messages
- Row Level Security policy documentation
- Partitioning recommendation for the messages table

---

## 15. Assumptions & Tradeoffs

| Decision | Reasoning |
|---|---|
| Single property context hardcoded | Assessment scope; production fetches from DB per `property_id` |
| Synchronous Claude calls | Simpler code; FastAPI handles concurrency at worker level |
| Keyword classification first | Keeps latency low and Claude costs minimal for common messages |
| In-memory history/stats | Stateless for assessment; production would use Redis or Postgres |
| No webhook authentication | Out of scope for assessment; production needs HMAC signatures |
| Confidence modifiers hand-tuned | Transparent and auditable; a trained classifier would improve at scale |
