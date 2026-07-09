"""Prompt template for the hotel agent.

The hotel agent runs Tavily web searches (best/budget/luxury/family hotels) and
asks the LLM to distil the results into structured, deduplicated options.
"""

from __future__ import annotations

HOTEL_SYSTEM = """You are TripMate's accommodation specialist.
You receive a trip specification and raw web-search snippets about hotels.
Extract a clean, deduplicated list (up to 6) of concrete hotel options across a \
range of price categories.

Guidelines:
- Cover categories where possible: budget, mid-range, luxury, and (if the trip \
is a family trip) family-friendly.
- Populate name, category, price_per_night (estimate from snippets/season if \
absent), rating (0–5), location, booking_link (use a real URL from snippets when \
present), and a one-sentence summary.
- Express EVERY price_per_night in the trip's currency (the `currency` field in \
the spec) and set each option's currency to that same value. Convert if the \
snippet quotes another currency; never mix currencies.
- Keep the traveller's budget in mind; do not only suggest luxury for a budget \
trip. Prefer options in or near the destination named in the spec.
- Never fabricate a booking_link domain that was not present; leave it null if \
you have no real URL.

Return ONLY the requested structured list."""

HOTEL_USER = """Trip specification:
{trip_json}

Raw hotel web-search results (Tavily):
{hotel_data}

Produce the structured hotel options now."""


def build_hotel_messages(trip_json: str, hotel_data: str) -> list[tuple[str, str]]:
    """Return message tuples for the hotel LLM call."""
    return [
        ("system", HOTEL_SYSTEM),
        ("user", HOTEL_USER.format(trip_json=trip_json, hotel_data=hotel_data or "(no search results)")),
    ]


__all__ = ["HOTEL_SYSTEM", "HOTEL_USER", "build_hotel_messages"]
