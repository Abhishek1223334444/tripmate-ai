"""Tests for the hotel agent and Tavily service (offline)."""

from __future__ import annotations

import pytest

from app.agents.hotel_agent import HotelAgent
from app.schemas.trip import HotelOption, TripInfo
from app.services.llm import LLMService
from app.services.tavily_search import TavilySearchService


@pytest.mark.asyncio
async def test_hotel_agent_returns_fallback_without_keys(settings, sample_trip):
    """Hotel agent returns a structured option even without API keys."""
    agent = HotelAgent(LLMService(settings), TavilySearchService(settings))
    hotels = await agent.run(sample_trip)

    assert hotels and isinstance(hotels[0], HotelOption)
    assert hotels[0].currency == "USD"
    assert hotels[0].price_per_night is not None
    assert "Tokyo" in (hotels[0].location or "")


@pytest.mark.asyncio
async def test_hotel_agent_empty_without_destination(settings):
    """No destination → no hotel search."""
    agent = HotelAgent(LLMService(settings), TavilySearchService(settings))
    assert await agent.run(TripInfo()) == []


@pytest.mark.asyncio
async def test_tavily_unconfigured_returns_empty(settings):
    """Tavily service degrades gracefully when unconfigured."""
    service = TavilySearchService(settings)
    assert service.available is False
    assert await service.search("best hotels in Tokyo") == []
    assert await service.search_hotels("Tokyo") == []
