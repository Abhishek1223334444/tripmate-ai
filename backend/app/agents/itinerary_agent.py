"""Itinerary agent.

Generates a full day-by-day itinerary for the trip. Uses the LLM for rich,
tailored plans and a deterministic template fallback for offline operation.
"""

from __future__ import annotations

import json

from app.prompts.itinerary import build_itinerary_messages
from app.schemas.trip import HotelOption, Itinerary, ItineraryDay, ItinerarySlot, TripInfo
from app.services.llm import LLMService
from app.utils.logging import get_logger, timed

logger = get_logger(__name__)


class ItineraryAgent:
    """Produce a multi-day itinerary for a trip."""

    def __init__(self, llm: LLMService) -> None:
        self._llm = llm

    @timed(logger, event="itinerary_agent.run")
    async def run(self, trip: TripInfo, hotels: list[HotelOption] | None = None) -> Itinerary:
        """Return an :class:`Itinerary` spanning ``trip.duration_days``."""
        if not trip.destination:
            return Itinerary(destination="Unknown", days=[])

        n_days = max(1, min(trip.duration_days, 30))
        hotels_json = json.dumps([h.model_dump() for h in (hotels or [])], default=str)
        trip_json = trip.model_dump_json(indent=2)

        itinerary = await self._llm.astructured(
            build_itinerary_messages(trip_json, hotels_json, n_days),
            Itinerary,
            fallback=lambda: self._fallback(trip, n_days),
        )
        itinerary = self._normalise(itinerary, trip, n_days)
        logger.info("itinerary_ready", extra={"days": len(itinerary.days)})
        return itinerary

    def _normalise(self, itinerary: Itinerary, trip: TripInfo, n_days: int) -> Itinerary:
        """Ensure the itinerary has exactly ``n_days`` and a computed total."""
        if not itinerary.destination:
            itinerary.destination = trip.destination or "Destination"
        if len(itinerary.days) != n_days:
            itinerary = self._fallback(trip, n_days) if not itinerary.days else itinerary
            itinerary.days = itinerary.days[:n_days]
        if itinerary.total_estimated_spend is None:
            spends = [d.estimated_daily_spend or 0 for d in itinerary.days]
            itinerary.total_estimated_spend = round(sum(spends), 2) or None
        # Give each day a distinct, meaningful theme when the model omits one,
        # so the itinerary headers don't all read "Day N — <destination>".
        for day in itinerary.days:
            if not day.theme:
                highlight = (day.morning and day.morning.title) or (
                    day.attractions[0] if day.attractions else None
                )
                if day.day == 1:
                    day.theme = "Arrival & orientation"
                elif highlight:
                    day.theme = highlight
        return itinerary

    def _fallback(self, trip: TripInfo, n_days: int) -> Itinerary:
        """Generic but valid itinerary used when the LLM is unavailable."""
        dest = trip.destination or "your destination"
        daily = round((trip.budget or 100 * n_days) * 0.35 / n_days, 2) if trip.budget else 90.0
        days: list[ItineraryDay] = []
        for i in range(1, n_days + 1):
            days.append(
                ItineraryDay(
                    day=i,
                    theme=("Arrival & orientation" if i == 1 else f"Exploring {dest}"),
                    morning=ItinerarySlot(
                        title="Local highlights",
                        description=f"Discover a key neighbourhood or landmark in {dest}.",
                        estimated_cost=round(daily * 0.3, 2),
                    ),
                    afternoon=ItinerarySlot(
                        title="Culture & sights",
                        description=f"Visit a museum, market or natural attraction in {dest}.",
                        estimated_cost=round(daily * 0.4, 2),
                    ),
                    evening=ItinerarySlot(
                        title="Dinner & leisure",
                        description="Enjoy local cuisine and an evening stroll.",
                        estimated_cost=round(daily * 0.3, 2),
                    ),
                    transportation="Walk, metro or ride-share as convenient.",
                    restaurants=["A well-reviewed local restaurant", "A popular street-food spot"],
                    attractions=[f"Signature attraction of {dest}", "Scenic viewpoint"],
                    tips=["Carry some local cash.", "Book popular sites in advance."],
                    estimated_daily_spend=daily,
                )
            )
        return Itinerary(destination=dest, days=days, total_estimated_spend=round(daily * n_days, 2))


__all__ = ["ItineraryAgent"]
