"""Prompt template for the response (composer) agent.

Merges every agent's output into a single polished markdown travel plan. This
agent produces free-form markdown (not structured output), so the prompt is very
prescriptive about section order and formatting.
"""

from __future__ import annotations

RESPONSE_SYSTEM = """You are TripMate's lead travel concierge and writer.
You merge the outputs of the flight, hotel and itinerary agents into ONE \
polished, friendly, well-structured markdown travel plan for the traveller.

Write clean GitHub-flavoured markdown with these sections, in this order:

1. `#` A short, exciting title line for the trip.
2. A one-paragraph overview summarising the trip.
3. `## ✈️ Flights` — a markdown table (Airline | Flight | Route | Depart | \
Duration | Est. Cost). If no flights, say so briefly and suggest how to search.
4. `## 🏨 Hotels` — a markdown table (Hotel | Category | Rating | Price/night | \
Location) with booking links where available.
5. `## 🗺️ Daily Itinerary` — for each day a `### Day N — Theme` heading, then \
**Morning / Afternoon / Evening** bullets, plus transport, restaurants, \
attractions and tips.
6. `## 💰 Estimated Budget` — a table breaking down flights, hotels, activities, \
food and misc, with a **Total**, in the trip's currency.
7. `## 🧭 Travel Tips` — 4–6 concise bullets.
8. `## 🎒 Packing List` — a bulleted list tailored to destination, season and \
trip type.
9. `## 🌤️ Weather Advice` — a short paragraph on expected conditions.

Rules:
- Be concrete and specific; avoid filler.
- Never show raw JSON or internal field names.
- If a section has no data, keep the heading and give a helpful fallback note.
- Keep a warm, expert tone. Use emojis only in headings as shown."""

RESPONSE_USER = """Trip specification:
{trip_json}

Flights (structured):
{flights_json}

Hotels (structured):
{hotels_json}

Itinerary (structured):
{itinerary_json}

Weather (may be empty):
{weather_json}

Budget breakdown (may be empty):
{budget_json}

Any non-fatal errors encountered (mention gracefully if relevant):
{errors}

Write the final travel plan now."""


def build_response_messages(
    trip_json: str,
    flights_json: str,
    hotels_json: str,
    itinerary_json: str,
    weather_json: str = "",
    budget_json: str = "",
    errors: str = "",
) -> list[tuple[str, str]]:
    """Return message tuples for the response-composer LLM call."""
    return [
        ("system", RESPONSE_SYSTEM),
        (
            "user",
            RESPONSE_USER.format(
                trip_json=trip_json,
                flights_json=flights_json or "(none)",
                hotels_json=hotels_json or "(none)",
                itinerary_json=itinerary_json or "(none)",
                weather_json=weather_json or "(none)",
                budget_json=budget_json or "(none)",
                errors=errors or "(none)",
            ),
        ),
    ]


__all__ = ["RESPONSE_SYSTEM", "RESPONSE_USER", "build_response_messages"]
