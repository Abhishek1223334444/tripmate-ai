"""LangGraph node implementations.

Each node is an async method that receives the current :class:`TripMateState`
and returns a partial update. Nodes are thin: they invoke an agent, convert its
Pydantic output to plain dicts for the state, and capture non-fatal errors so a
single failing step never aborts the whole plan.
"""

from __future__ import annotations

import time
from datetime import date

from app.container import Container
from app.graph.state import TripMateState
from app.schemas.trip import (
    FlightOption,
    HotelOption,
    Itinerary,
    TripInfo,
    WeatherAdvice,
)
from app.utils.logging import get_logger

logger = get_logger(__name__)


class GraphNodes:
    """Bind graph nodes to a dependency container."""

    def __init__(self, container: Container) -> None:
        self._c = container

    # -- helpers ----------------------------------------------------------
    @staticmethod
    def _today(state: TripMateState) -> date:
        raw = state.get("today")
        return date.fromisoformat(raw) if raw else date.today()

    @staticmethod
    def _mark(state: TripMateState, key: str, start: float) -> dict:
        """Return a metadata patch recording a node's duration."""
        meta = dict(state.get("metadata") or {})
        timings = dict(meta.get("timings_ms") or {})
        timings[key] = round((time.perf_counter() - start) * 1000, 2)
        meta["timings_ms"] = timings
        return meta

    # -- nodes ------------------------------------------------------------
    async def parse_trip(self, state: TripMateState) -> dict:
        """Parse the user message into structured trip info."""
        start = time.perf_counter()
        errors: list[str] = []
        try:
            history_text = "\n".join(
                f"{m.get('role')}: {m.get('content')}" for m in state.get("messages", [])[-6:]
            )
            trip = await self._c.parser_agent.parse(
                state["user_message"], today=self._today(state), history=history_text
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("parse_node_failed", exc_info=exc)
            trip = TripInfo()
            errors.append("Could not fully understand the request; used best-effort defaults.")
        return {"trip_info": trip.model_dump(mode="json"), "errors": errors, "metadata": self._mark(state, "parse", start)}

    async def find_flights(self, state: TripMateState) -> dict:
        """Run the flight agent."""
        start = time.perf_counter()
        trip = TripInfo.model_validate(state.get("trip_info") or {})
        errors: list[str] = []
        flights: list[FlightOption] = []
        try:
            flights = await self._c.flight_agent.run(trip)
        except Exception as exc:  # noqa: BLE001
            logger.error("flight_node_failed", exc_info=exc)
            errors.append("Flight search failed; estimates may be missing.")
        return {
            "flights": [f.model_dump(mode="json") for f in flights],
            "errors": errors,
            "metadata": self._mark(state, "flights", start),
        }

    async def find_hotels(self, state: TripMateState) -> dict:
        """Run the hotel agent."""
        start = time.perf_counter()
        trip = TripInfo.model_validate(state.get("trip_info") or {})
        errors: list[str] = []
        hotels: list[HotelOption] = []
        try:
            hotels = await self._c.hotel_agent.run(trip)
        except Exception as exc:  # noqa: BLE001
            logger.error("hotel_node_failed", exc_info=exc)
            errors.append("Hotel search failed; recommendations may be limited.")
        return {
            "hotels": [h.model_dump(mode="json") for h in hotels],
            "errors": errors,
            "metadata": self._mark(state, "hotels", start),
        }

    async def build_itinerary(self, state: TripMateState) -> dict:
        """Run the itinerary agent (and fetch optional weather)."""
        start = time.perf_counter()
        trip = TripInfo.model_validate(state.get("trip_info") or {})
        hotels = [HotelOption.model_validate(h) for h in state.get("hotels", [])]
        errors: list[str] = []
        try:
            itinerary = await self._c.itinerary_agent.run(trip, hotels)
        except Exception as exc:  # noqa: BLE001
            logger.error("itinerary_node_failed", exc_info=exc)
            itinerary = Itinerary(destination=trip.destination or "Destination", days=[])
            errors.append("Itinerary generation failed.")

        weather_patch: dict | None = None
        try:
            if trip.destination:
                advice = await self._c.weather.get_advice(trip.destination)
                weather_patch = advice.model_dump(mode="json") if advice else None
        except Exception as exc:  # noqa: BLE001
            logger.warning("weather_lookup_failed", extra={"detail": str(exc)})

        return {
            "itinerary": itinerary.model_dump(mode="json"),
            "weather": weather_patch,
            "errors": errors,
            "metadata": self._mark(state, "itinerary", start),
        }

    async def compose_response(self, state: TripMateState) -> dict:
        """Run the response agent to produce the final markdown + budget."""
        start = time.perf_counter()
        trip = TripInfo.model_validate(state.get("trip_info") or {})
        flights = [FlightOption.model_validate(f) for f in state.get("flights", [])]
        hotels = [HotelOption.model_validate(h) for h in state.get("hotels", [])]
        itinerary = Itinerary.model_validate(state.get("itinerary") or {"destination": trip.destination or "Destination"})
        weather = WeatherAdvice.model_validate(state["weather"]) if state.get("weather") else None

        markdown, budget = await self._c.response_agent.run(
            trip, flights, hotels, itinerary, weather, errors=state.get("errors", [])
        )
        assistant_msg = {"role": "assistant", "content": markdown}
        return {
            "final_response": markdown,
            "budget": budget.model_dump(mode="json"),
            "messages": [assistant_msg],
            "metadata": self._mark(state, "response", start),
        }

    async def handle_unclear(self, state: TripMateState) -> dict:
        """Fallback node when no destination could be determined."""
        msg = (
            "I'd love to plan your trip! Could you tell me **where** you'd like to go, "
            "for **how long**, and roughly **when** and your **budget**?\n\n"
            "For example: _\"Plan a 7-day trip to Japan in October with a $2500 budget.\"_"
        )
        return {"final_response": msg, "messages": [{"role": "assistant", "content": msg}]}


__all__ = ["GraphNodes"]
