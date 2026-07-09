"""Trip-parser agent.

Converts a free-form user message into a structured :class:`TripInfo`. Uses the
LLM for robust extraction, but ships a deterministic heuristic fallback so the
system still functions (and tests run) without an API key.
"""

from __future__ import annotations

import re
from datetime import date

from app.config import settings
from app.prompts.parser import build_parser_messages
from app.schemas.trip import TripInfo
from app.services.llm import LLMService
from app.utils.logging import get_logger

logger = get_logger(__name__)

_MONTHS = {
    m: i
    for i, m in enumerate(
        ["january", "february", "march", "april", "may", "june", "july",
         "august", "september", "october", "november", "december"],
        start=1,
    )
}


class ParserAgent:
    """Extract structured trip information from natural language."""

    def __init__(self, llm: LLMService) -> None:
        self._llm = llm

    async def parse(self, message: str, *, today: date, history: str = "") -> TripInfo:
        """Return a :class:`TripInfo` extracted from ``message``."""
        messages = build_parser_messages(message=message, current_date=today.isoformat(), history=history)
        trip = await self._llm.astructured(
            messages, TripInfo, fallback=lambda: self._heuristic(message, today)
        )
        # Keep duration and dates internally consistent.
        trip = self._reconcile(trip)
        # Fall back to the configured default origin only when the user did
        # not mention a departure city.
        if not trip.origin and settings.default_origin:
            trip.origin = settings.default_origin
        logger.info(
            "trip_parsed",
            extra={"destination": trip.destination, "origin": trip.origin, "days": trip.duration_days},
        )
        return trip

    # -- fallback heuristics ---------------------------------------------
    def _heuristic(self, message: str, today: date) -> TripInfo:
        """Best-effort regex extraction when the LLM is unavailable."""
        text = message.lower()
        info = TripInfo()

        if (m := re.search(r"(\d+)\s*(?:days?|nights?)", text)):
            info.duration_days = max(1, min(60, int(m.group(1))))
        if (m := re.search(r"(?:budget|for)\s*(?:of\s*)?[\$€£]?\s*([\d,]{3,})", text)):
            info.budget = float(m.group(1).replace(",", ""))
        if "$" in message:
            info.currency = "USD"
        if (m := re.search(r"(\d+)\s*(?:people|persons?|passengers?|travellers?|adults?)", text)):
            info.passengers = max(1, min(20, int(m.group(1))))

        for trip_type in ("honeymoon", "family", "solo", "business", "adventure", "backpacking"):
            if trip_type in text:
                info.trip_type = trip_type
                if trip_type == "honeymoon":
                    info.passengers = max(info.passengers, 2)
                break

        # "to <place>" / "visit <place>" destination guess.
        if (m := re.search(r"(?:to|visit|in)\s+([A-Z][a-zA-Z]+(?:\s[A-Z][a-zA-Z]+)?)", message)):
            info.destination = m.group(1).strip()
        if (m := re.search(r"from\s+([A-Z][a-zA-Z]+)", message)):
            info.origin = m.group(1).strip()

        # Month mention -> start date on the 1st (this year or next).
        for name, num in _MONTHS.items():
            if name in text:
                year = today.year if num >= today.month else today.year + 1
                info.start_date = date(year, num, 1)
                break

        return info

    @staticmethod
    def _reconcile(trip: TripInfo) -> TripInfo:
        """Fill missing end date from duration (and vice-versa)."""
        from datetime import timedelta

        if trip.start_date and not trip.end_date:
            trip.end_date = trip.start_date + timedelta(days=max(trip.duration_days - 1, 0))
        if trip.start_date and trip.end_date:
            span = (trip.end_date - trip.start_date).days + 1
            if span >= 1:
                trip.duration_days = min(span, 60)
        return trip


__all__ = ["ParserAgent"]
