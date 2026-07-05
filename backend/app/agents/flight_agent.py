"""Flight agent.

Combines AviationStack operational data with an LLM ranking/estimation step to
produce priced, ranked :class:`FlightOption` suggestions. Prices are estimated
because AviationStack does not expose fares.
"""

from __future__ import annotations

import json

from app.prompts.flight import build_flight_messages
from app.schemas.trip import FlightOption, FlightOptions, TripInfo
from app.services.aviationstack import AviationStackService
from app.services.llm import LLMService
from app.utils.logging import get_logger, timed

logger = get_logger(__name__)


class FlightAgent:
    """Search and rank flight options for a trip."""

    def __init__(self, llm: LLMService, flights: AviationStackService) -> None:
        self._llm = llm
        self._flights = flights

    @timed(logger, event="flight_agent.run")
    async def run(self, trip: TripInfo) -> list[FlightOption]:
        """Return up to a handful of ranked flight options for ``trip``."""
        if not trip.destination:
            return []

        raw = await self._flights.search_flights(trip.origin, trip.destination, limit=10)
        trip_json = trip.model_dump_json(indent=2)
        flight_data = json.dumps(raw, indent=2, default=str) if raw else ""

        result = await self._llm.astructured(
            build_flight_messages(trip_json, flight_data),
            FlightOptions,
            fallback=lambda: self._fallback(trip),
        )
        options = result.options[:4]
        logger.info("flights_ready", extra={"count": len(options), "sourced": len(raw)})
        return options

    def _fallback(self, trip: TripInfo) -> FlightOptions:
        """Deterministic placeholder when the LLM is unavailable."""
        origin = trip.origin or "your city"
        dest = trip.destination or "destination"
        est = round((trip.budget or 1200) * 0.35 / max(trip.passengers, 1), 2) if trip.budget else 650.0
        return FlightOptions(
            options=[
                FlightOption(
                    airline="Representative Carrier",
                    flight_number="TM100",
                    origin=origin,
                    destination=dest,
                    duration="est. varies",
                    stops=0,
                    estimated_cost=est,
                    currency=trip.currency,
                    confidence=0.3,
                    booking_hint="Configure a flight API key for live options.",
                )
            ]
        )


__all__ = ["FlightAgent"]
