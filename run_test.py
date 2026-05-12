"""
run_test.py -- Live integration test suite.

Sends real HTTP requests to a running server (http://localhost:8000).
Start the server first:
    .venv\\Scripts\\python -m uvicorn app.main:app --reload

Tests 6 different guest message scenarios covering every major classification,
then calls /analytics/stats and /analytics/conversations to show extra features.
"""

import io
import json
import sys
import urllib.request
from datetime import datetime, timezone

# Force UTF-8 on Windows so emoji/unicode in AI replies render cleanly
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

BASE = "http://localhost:8000"
SEP = "-" * 70


def post_message(payload: dict) -> dict:
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        f"{BASE}/webhook/message",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


def get_json(path: str) -> dict:
    with urllib.request.urlopen(f"{BASE}{path}") as r:
        return json.loads(r.read())


def print_result(label: str, body: dict):
    print(f"\n{SEP}")
    print(f"  {label}")
    print(SEP)
    print(f"  query_type      : {body['query_type']}")
    print(f"  action          : {body['action']}")
    print(f"  confidence      : {body['confidence_score']}")
    print(f"  sentiment       : {body['sentiment']}")
    print(f"  priority        : {body['priority_level']}  (urgency={body['urgency_score']})")
    print(f"  language        : {body['detected_language']}")
    print(f"  intents         : {body['detected_intents']}")
    print(f"  ai_used         : {body['ai_used']}")
    print(f"  message_id      : {body['message_id']}")
    print(f"\n  drafted reply:")
    reply = body["drafted_reply"].encode("utf-8", errors="replace").decode("utf-8")
    for line in reply.splitlines():
        print(f"    {line}")
    print()


NOW = datetime.now(tz=timezone.utc).isoformat()

SCENARIOS = [
    {
        "_label": "1. AVAILABILITY + PRICING  (multi-intent, should → agent_review or auto_send)",
        "source": "whatsapp",
        "guest_name": "Rahul Sharma",
        "message": "Is the villa available from April 20 to 24? What is the rate for 2 adults?",
        "timestamp": NOW,
        "booking_ref": "NIS-2024-0891",
        "property_id": "villa-b1",
    },
    {
        "_label": "2. POST-SALES CHECK-IN FAQ  (should → auto_send, confidence ≥ 0.90)",
        "source": "whatsapp",
        "guest_name": "Sara Lee",
        "message": "Hi! What is the WiFi password and what time can we check in?",
        "timestamp": NOW,
        "booking_ref": "NIS-2024-0950",
        "property_id": "villa-b1",
    },
    {
        "_label": "3. COMPLAINT — AC not working  (must → escalate, confidence ≤ 0.50)",
        "source": "direct",
        "guest_name": "James Cooper",
        "message": "The air conditioning is not working. It is unbearably hot.",
        "timestamp": NOW,
        "booking_ref": "NIS-2024-1001",
        "property_id": "villa-b1",
    },
    {
        "_label": "4. REFUND DEMAND  (must → escalate regardless of confidence)",
        "source": "direct",
        "guest_name": "Neha Kapoor",
        "message": "I want a full refund immediately. This is absolutely unacceptable.",
        "timestamp": NOW,
        "booking_ref": "NIS-2024-0877",
        "property_id": "villa-b1",
    },
    {
        "_label": "5. 3AM CRITICAL — No hot water (P1_critical priority)",
        "source": "whatsapp",
        "guest_name": "Priya Mehta",
        "message": "There is no hot water and we have guests arriving for breakfast in 4 hours. This is unacceptable. I want a refund for tonight.",
        "timestamp": NOW,
        "booking_ref": "NIS-2024-1042",
        "property_id": "villa-b1",
    },
    {
        "_label": "6. SPECIAL REQUEST — early check-in + chef (should → agent_review)",
        "source": "airbnb",
        "guest_name": "Alex Martin",
        "message": "Can we do an early check-in at 10am? Also would like to book a chef for dinner on Saturday.",
        "timestamp": NOW,
        "booking_ref": "NIS-2024-1055",
        "property_id": "villa-b1",
    },
]


def main():
    # 1. Health check
    print(f"\n{SEP}")
    print("  HEALTH CHECK")
    print(SEP)
    health = get_json("/health")
    print(f"  status: {health['status']}  |  version: {health['version']}")

    # 2. Run all message scenarios
    for scenario in SCENARIOS:
        label = scenario.pop("_label")
        try:
            result = post_message(scenario)
            print_result(label, result)
        except Exception as e:
            print(f"\n  ERROR on scenario '{label}': {e}")

    # 3. Conversation history for a booking_ref
    print(f"\n{SEP}")
    print("  CONVERSATION HISTORY  (booking_ref=NIS-2024-0950)")
    print(SEP)
    try:
        conv = get_json("/analytics/conversations/NIS-2024-0950")
        print(f"  message_count: {conv['message_count']}")
        for i, msg in enumerate(conv["messages"], 1):
            content_preview = msg["content"][:100].replace("\n", " ")
            print(f"  [{i}] {msg['role']:>9}: {content_preview}")
    except Exception as e:
        print(f"  Could not fetch history: {e}")

    # 4. Session stats
    print(f"\n{SEP}")
    print("  SESSION STATISTICS  (/analytics/stats)")
    print(SEP)
    try:
        stats = get_json("/analytics/stats")
        print(f"  total processed    : {stats['total_messages_processed']}")
        print(f"  avg confidence     : {stats['average_confidence_score']}")
        print(f"  by query type      : {stats['breakdown_by_query_type']}")
        print(f"  by action          : {stats['breakdown_by_action']}")
        print(f"  by priority        : {stats['breakdown_by_priority']}")
        print(f"  by language        : {stats['breakdown_by_language']}")
    except Exception as e:
        print(f"  Could not fetch stats: {e}")

    print(f"\n{SEP}\n  All tests complete.\n{SEP}\n")


if __name__ == "__main__":
    main()
