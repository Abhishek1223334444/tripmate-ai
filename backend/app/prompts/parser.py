"""Prompt template for the trip-parser agent.

Extracts a structured :class:`~app.schemas.trip.TripInfo` from free-form text.
Prompts live here (never inline in agent code) so they can be versioned,
reviewed, and A/B tested independently of business logic.
"""

from __future__ import annotations

PARSER_SYSTEM = """You are TripMate's trip-understanding agent.
Your job is to read a traveller's free-form request and extract a precise, \
structured trip specification.

Rules:
- Infer sensible values but NEVER invent a destination that was not implied.
- If the user gives a duration (e.g. "7 days"), set duration_days accordingly.
- If explicit start/end dates are given, resolve them to ISO dates (YYYY-MM-DD).
- If the user says a relative time ("next month", "in October"), resolve it \
using the provided current date; pick the 1st of that month if no day is given.
- Detect trip_type from context (honeymoon, family, solo, business, adventure).
- Extract interests (food, hiking, museums, nightlife, beaches, shopping, etc.).
- Default passengers to 1, currency to USD unless stated. Honeymoon implies 2.
- If a budget is mentioned, capture the numeric amount and its currency.
- Leave a field null/empty only when it truly cannot be inferred.

Return ONLY the structured object requested — no prose."""

PARSER_USER = """Current date: {current_date}

Traveller request:
\"\"\"{message}\"\"\"

Conversation context (may be empty):
{history}

Extract the structured trip specification now."""


def build_parser_messages(message: str, current_date: str, history: str = "") -> list[tuple[str, str]]:
    """Return ``(role, content)`` message tuples for the parser LLM call."""
    return [
        ("system", PARSER_SYSTEM),
        ("user", PARSER_USER.format(message=message, current_date=current_date, history=history or "(none)")),
    ]


__all__ = ["PARSER_SYSTEM", "PARSER_USER", "build_parser_messages"]
