"""
history.py — Simple in-memory store for conversation history.

Stores the last 5 messages per booking_ref.
"""

from typing import Dict, List

# In-memory store: booking_ref -> list of messages
# Format of message: {"role": "user" | "assistant", "content": "message text"}
_conversation_history: Dict[str, List[Dict[str, str]]] = {}

def add_message(booking_ref: str | None, role: str, content: str) -> None:
    """Add a message to the conversation history for a booking_ref."""
    if not booking_ref:
        return
    
    if booking_ref not in _conversation_history:
        _conversation_history[booking_ref] = []
        
    _conversation_history[booking_ref].append({"role": role, "content": content})
    
    # Keep only the last 5 messages
    if len(_conversation_history[booking_ref]) > 5:
        _conversation_history[booking_ref] = _conversation_history[booking_ref][-5:]

def get_history(booking_ref: str | None) -> List[Dict[str, str]]:
    """Get the conversation history for a booking_ref."""
    if not booking_ref:
        return []
    return _conversation_history.get(booking_ref, [])
