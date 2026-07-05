"""Tests for the itinerary and response agents (offline)."""

from __future__ import annotations

import pytest

from app.agents.itinerary_agent import ItineraryAgent
from app.agents.response_agent import ResponseAgent
from app.schemas.trip import Itinerary, TripInfo
from app.services.llm import LLMService


@pytest.mark.asyncio
async def test_itinerary_has_exact_number_of_days(settings, sample_trip):
    """The itinerary must span exactly the requested number of days."""
    agent = ItineraryAgent(LLMService(settings))
    itinerary = await agent.run(sample_trip, hotels=[])

    assert isinstance(itinerary, Itinerary)
    assert len(itinerary.days) == sample_trip.duration_days
    assert [d.day for d in itinerary.days] == list(range(1, sample_trip.duration_days + 1))
    for day in itinerary.days:
        assert day.morning and day.afternoon and day.evening
        assert day.estimated_daily_spend is not None
    assert itinerary.total_estimated_spend is not None


@pytest.mark.asyncio
async def test_response_agent_builds_full_markdown(settings, sample_trip):
    """The response agent assembles every required section and a budget."""
    llm = LLMService(settings)
    flights = await __import__("app.agents.flight_agent", fromlist=["FlightAgent"]).FlightAgent(
        llm, __import__("app.services.aviationstack", fromlist=["AviationStackService"]).AviationStackService(settings)
    ).run(sample_trip)
    itinerary = await ItineraryAgent(llm).run(sample_trip, hotels=[])

    markdown, budget = await ResponseAgent(llm).run(sample_trip, flights, [], itinerary, weather=None)

    for section in ("## ✈️ Flights", "## 🏨 Hotels", "## 🗺️ Daily Itinerary", "## 💰 Estimated Budget",
                    "## 🧭 Travel Tips", "## 🎒 Packing List", "## 🌤️ Weather Advice"):
        assert section in markdown
    assert budget.total >= 0
    assert budget.currency == "USD"


def test_budget_breakdown_total(settings, sample_trip):
    """Budget total equals the sum of its categories."""
    from app.schemas.trip import BudgetBreakdown

    b = BudgetBreakdown(currency="USD", flights=800, hotels=500, activities=200, food=150, misc=50)
    assert b.total == 1700.0
