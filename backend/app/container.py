"""Dependency-injection container.

Constructs and holds the single set of services and agents used across the app.
Building everything in one place (instead of module-level globals) keeps wiring
explicit and makes it trivial to swap implementations in tests.
"""

from __future__ import annotations

from app.agents.flight_agent import FlightAgent
from app.agents.hotel_agent import HotelAgent
from app.agents.itinerary_agent import ItineraryAgent
from app.agents.parser_agent import ParserAgent
from app.agents.response_agent import ResponseAgent
from app.config import Settings, settings as default_settings
from app.services.aviationstack import AviationStackService
from app.services.currency import CurrencyService
from app.services.llm import LLMService
from app.services.pdf import PDFService
from app.services.tavily_search import TavilySearchService
from app.services.weather import WeatherService


class Container:
    """Holds application services and agents (built once, injected everywhere)."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or default_settings

        # Services
        self.llm = LLMService(self.settings)
        self.aviationstack = AviationStackService(self.settings)
        self.tavily = TavilySearchService(self.settings)
        self.weather = WeatherService(self.settings)
        self.currency = CurrencyService(self.settings)
        self.pdf = PDFService()

        # Agents (services injected in)
        self.parser_agent = ParserAgent(self.llm)
        self.flight_agent = FlightAgent(self.llm, self.aviationstack)
        self.hotel_agent = HotelAgent(self.llm, self.tavily)
        self.itinerary_agent = ItineraryAgent(self.llm)
        self.response_agent = ResponseAgent(self.llm)


__all__ = ["Container"]
