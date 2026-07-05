"""Tests for the flight agent and AviationStack service (offline)."""

from __future__ import annotations

import pytest

from app.agents.flight_agent import FlightAgent
from app.schemas.trip import FlightOption, TripInfo
from app.services.aviationstack import AviationStackService
from app.services.llm import LLMService


@pytest.mark.asyncio
async def test_flight_agent_returns_fallback_without_keys(settings, sample_trip):
    """With no LLM/flight keys, the agent still returns a valid option."""
    agent = FlightAgent(LLMService(settings), AviationStackService(settings))
    options = await agent.run(sample_trip)

    assert isinstance(options, list)
    assert options and isinstance(options[0], FlightOption)
    assert options[0].origin == "Delhi"
    assert options[0].destination == "Tokyo"
    assert options[0].estimated_cost is not None


@pytest.mark.asyncio
async def test_flight_agent_empty_without_destination(settings):
    """No destination → no flight search performed."""
    agent = FlightAgent(LLMService(settings), AviationStackService(settings))
    assert await agent.run(TripInfo()) == []


@pytest.mark.asyncio
async def test_aviationstack_unconfigured_returns_empty(settings):
    """The flight service degrades gracefully when unconfigured."""
    service = AviationStackService(settings)
    assert service.available is False
    assert await service.search_flights("DEL", "HND") == []


def test_aviationstack_normalise():
    """Raw AviationStack records are flattened to the agent's fields."""
    record = {
        "airline": {"name": "ANA"},
        "flight": {"iata": "NH838"},
        "departure": {"airport": "Indira Gandhi Intl", "iata": "DEL", "scheduled": "2026-10-01T09:00:00+00:00"},
        "arrival": {"airport": "Haneda", "iata": "HND", "scheduled": "2026-10-01T20:00:00+00:00"},
        "flight_status": "scheduled",
    }
    norm = AviationStackService._normalise(record)
    assert norm["airline"] == "ANA"
    assert norm["flight_number"] == "NH838"
    assert norm["departure_iata"] == "DEL"
    assert norm["arrival_iata"] == "HND"
