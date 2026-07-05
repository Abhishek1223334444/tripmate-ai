"""Prompt template for the flight agent.

The flight agent uses AviationStack for real route/airline data, then asks the
LLM to rank and enrich options (estimated cost, duration, confidence) because
AviationStack does not return prices.
"""

from __future__ import annotations

FLIGHT_SYSTEM = """You are TripMate's flight specialist.
You are given a trip specification and raw flight/route data from a flights API.
Produce a short list (up to 4) of realistic flight options for the traveller.

Guidelines:
- Prefer options matching the origin, destination and dates in the trip spec.
- AviationStack does not include ticket prices; ESTIMATE a realistic economy \
fare per passenger for the route and season, and note it as an estimate.
- Fill airline, flight_number, departure, arrival, duration and stops from the \
provided data when available; otherwise estimate reasonably and lower confidence.
- confidence reflects how well the option matches the request and how much was \
estimated vs. sourced (1.0 = fully sourced exact match, 0.3 = mostly estimated).
- Respect the traveller's budget when ranking; cheaper viable options first.

Return ONLY the requested structured list."""

FLIGHT_USER = """Trip specification:
{trip_json}

Raw flight/route data from AviationStack (may be empty or partial):
{flight_data}

Produce the ranked flight options now."""


def build_flight_messages(trip_json: str, flight_data: str) -> list[tuple[str, str]]:
    """Return message tuples for the flight LLM call."""
    return [
        ("system", FLIGHT_SYSTEM),
        ("user", FLIGHT_USER.format(trip_json=trip_json, flight_data=flight_data or "(no API data)")),
    ]


__all__ = ["FLIGHT_SYSTEM", "FLIGHT_USER", "build_flight_messages"]
