"""Hotel agent.

Runs Tavily searches across price categories and uses the LLM to distil the
snippets into structured :class:`HotelOption` records.
"""

from __future__ import annotations

import json

from app.prompts.hotel import build_hotel_messages
from app.schemas.trip import HotelOption, HotelOptions, TripInfo
from app.services.llm import LLMService
from app.services.tavily_search import TavilySearchService
from app.utils.logging import get_logger, timed

logger = get_logger(__name__)


class HotelAgent:
    """Search and structure hotel options for a trip."""

    def __init__(self, llm: LLMService, search: TavilySearchService) -> None:
        self._llm = llm
        self._search = search

    @timed(logger, event="hotel_agent.run")
    async def run(self, trip: TripInfo) -> list[HotelOption]:
        """Return a spread of hotel options for ``trip``."""
        if not trip.destination:
            return []

        budget_hint = ""
        if trip.budget:
            budget_hint = f"under {int(trip.budget)} {trip.currency} total"
        raw = await self._search.search_hotels(trip.destination, budget_hint)

        trip_json = trip.model_dump_json(indent=2)
        hotel_data = json.dumps(self._compact(raw), indent=2, default=str) if raw else ""
        result = await self._llm.astructured(
            build_hotel_messages(trip_json, hotel_data),
            HotelOptions,
            fallback=lambda: self._fallback(trip),
        )
        options = result.options[:6]
        logger.info("hotels_ready", extra={"count": len(options), "sourced": len(raw)})
        return options

    @staticmethod
    def _compact(raw: list[dict], *, max_items: int = 8, content_chars: int = 400) -> list[dict]:
        """Trim search results so the prompt stays within the model's token limit.

        Keeps the highest-scoring results and truncates each snippet, since the
        raw Tavily ``content`` fields are large enough to blow the request size.
        """
        ranked = sorted(raw, key=lambda r: r.get("score") or 0, reverse=True)
        compact: list[dict] = []
        for r in ranked[:max_items]:
            content = (r.get("content") or "")[:content_chars]
            compact.append(
                {
                    "title": r.get("title"),
                    "url": r.get("url"),
                    "content": content,
                    "angle": r.get("angle"),
                }
            )
        return compact

    def _fallback(self, trip: TripInfo) -> HotelOptions:
        """Deterministic placeholder when the LLM is unavailable."""
        dest = trip.destination or "destination"
        base = round((trip.budget or 1000) * 0.30 / max(trip.duration_days, 1), 2) if trip.budget else 120.0
        return HotelOptions(
            options=[
                HotelOption(
                    name=f"Central {dest} Stay",
                    category="mid-range",
                    price_per_night=base,
                    currency=trip.currency,
                    rating=4.2,
                    location=f"City centre, {dest}",
                    summary="Configure a hotel search API key for live recommendations.",
                )
            ]
        )


__all__ = ["HotelAgent"]
