# Nistula Technical Assessment — Part 3: Thinking Questions

> **Scenario**: It is 3am. A guest at Villa B1 sends a WhatsApp message:
> *"There is no hot water and we have guests arriving for breakfast in 4 hours. This is unacceptable. I want a refund for tonight."*

---

## Question A — The Immediate AI Response

**Message sent at 3am:**

> Hi Priya, I am so sorry — no hot water at this hour with guests arriving is completely unacceptable and I genuinely apologise. I have flagged this as an emergency right now. Our on-call caretaker will be at Villa B1 within the next 30 minutes to restore hot water. You will receive a call confirming this in the next 10 minutes. Our team will personally address your refund request first thing in the morning.

**Why this wording:**
The reply opens with immediate, unconditional empathy rather than deflection — guests in distress need to feel heard before anything else. It commits to a specific, credible timeline ("30 minutes", "10 minutes") rather than vague promises, which restores trust at 3am. The refund is acknowledged but deliberately deferred to a human decision in the morning, which is both the honest and the legally safe approach.

---

## Question B — The Full System Response

**What gets triggered:**

1. The `complaint` query type and `refund` keyword are detected → action forced to `escalate`, priority set to `P1_critical` (urgency score ≥ 0.90 due to "3am" + "no water" + "guests arriving" patterns).
2. A PagerDuty/Opsgenie alert fires an automated **SMS + phone call** to the on-call caretaker for Villa B1.
3. A Slack message is posted to `#urgent-maintenance` with the full guest message, booking_ref, and property details.
4. An email alert is sent to the Property Manager.
5. The inbound message, AI classification, urgency score, and escalation action are written to the `messages` and `ai_interactions` tables in Postgres. An `audit_log` row is also created.

**If no human responds in 30 minutes:**
A Celery background worker monitors the escalation ticket. If the caretaker has not marked it "acknowledged" within 30 minutes, the system fires a second-level escalation: automated phone call to the Regional Property Manager, and the Slack alert is upgraded to `@channel` in `#exec-alerts`.

---

## Question C — Learning & Prevention

**What the system does with the pattern:**

The analytics pipeline tracks `complaint` intents tagged with keywords from a defined set ("hot water", "geyser", "shower"). After the third occurrence at Villa B1 within 60 days, it:
1. Raises a `RecurringIssue` alert in the operations dashboard, surfacing the pattern automatically.
2. Creates a maintenance ticket in the property management system tagged as `hardware_failure` + `recurring`.

**Proactive features to prevent the fourth complaint:**

1. **IoT sensor integration**: A smart temperature sensor is fitted on the water heater. If the tank temperature drops below 45°C, it triggers a maintenance alert silently — before any guest is affected.
2. **Pre-checkin automated message**: Until the hardware is permanently replaced, every guest checking into Villa B1 receives an automated WhatsApp message 24 hours before arrival: *"The villa has a quick-reset breaker for the geyser in the utility room if the water temperature drops overnight — your caretaker is also on call until 10pm."* This eliminates the 3am panic even if the hardware misfires.
3. **Proactive maintenance scheduling**: The system learns that this property's geyser fails under high-occupancy loads. It automatically schedules a service visit after every two consecutive bookings.

---

## Summary: Extra Features Implemented Beyond the Brief

| Feature | Value |
|---|---|
| **Multilingual detection** | Guests who write in Hindi, Arabic, Russian get replies in their language |
| **P1–P4 urgency scoring** | Agents triage their queue by priority, not arrival time |
| **Conversation memory (5 turns)** | Claude has context — no repeated questions |
| **`/analytics/stats`** | Real-time session KPIs for dashboards |
| **`/analytics/conversations/{ref}`** | Agents see the full message thread per booking |
| **LRU property context cache** | Zero I/O overhead on repeat lookups |
| **Dockerfile** | One-command cloud deployment |
| **AI Safety hardcodes** | Refunds, abuse, and complaints always bypass AI confidence |
| **Robust schema.sql** | Soft deletes, audit triggers, TSVECTOR search, RLS policy |
