"""
property_context.py — Static property fact-sheet injected into every Claude prompt.

In a production system this would be fetched from a database per property_id.
For the assessment, we use a single hardcoded context block for villa-b1.
"""

from functools import lru_cache

VILLA_B1_CONTEXT = """
Property: Villa B1, Assagao, North Goa
Bedrooms: 3
Max guests: 6
Private pool: Yes
Check-in: 2pm
Check-out: 11am
Base rate: INR 18,000 per night (up to 4 guests)
Extra guest: INR 2,000 per night per person
WiFi password: Nistula@2024
Caretaker: Available 8am to 10pm
Chef on call: Yes, pre-booking required
Availability April 20-24: Available
Cancellation: Free up to 7 days before check-in
""".strip()

# Map property_id → context string.
# Extend this dict as more properties are onboarded.
PROPERTY_CONTEXT_MAP: dict[str, str] = {
    "villa-b1": VILLA_B1_CONTEXT,
}

DEFAULT_CONTEXT = VILLA_B1_CONTEXT  # Fallback when property_id is unknown.


@lru_cache(maxsize=128)
def get_property_context(property_id: str | None) -> str:
    """Return the property fact-sheet for the given property_id.

    Falls back to the default villa context if the id is unknown or absent.
    """
    if property_id and property_id in PROPERTY_CONTEXT_MAP:
        return PROPERTY_CONTEXT_MAP[property_id]
    return DEFAULT_CONTEXT
