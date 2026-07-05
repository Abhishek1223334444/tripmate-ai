"""Response (composer) agent.

Merges every agent's structured output into a single polished markdown plan.
Also computes the estimated budget breakdown. Uses the LLM to write the prose,
falling back to a fully deterministic markdown builder when offline — so a
complete, readable plan is always returned.
"""

from __future__ import annotations

import json

from app.prompts.response import build_response_messages
from app.schemas.trip import (
    BudgetBreakdown,
    FlightOption,
    HotelOption,
    Itinerary,
    TripInfo,
    WeatherAdvice,
)
from app.services.llm import LLMService
from app.utils.logging import get_logger, timed

logger = get_logger(__name__)


class ResponseAgent:
    """Compose the final markdown answer and budget."""

    def __init__(self, llm: LLMService) -> None:
        self._llm = llm

    @timed(logger, event="response_agent.run")
    async def run(
        self,
        trip: TripInfo,
        flights: list[FlightOption],
        hotels: list[HotelOption],
        itinerary: Itinerary,
        weather: WeatherAdvice | None = None,
        errors: list[str] | None = None,
    ) -> tuple[str, BudgetBreakdown]:
        """Return ``(markdown, budget)`` for the assembled plan."""
        budget = self.estimate_budget(trip, flights, hotels, itinerary)
        markdown = await self._llm.acomplete(
            build_response_messages(
                trip_json=trip.model_dump_json(indent=2),
                flights_json=json.dumps([f.model_dump() for f in flights], default=str),
                hotels_json=json.dumps([h.model_dump() for h in hotels], default=str),
                itinerary_json=itinerary.model_dump_json(indent=2),
                weather_json=weather.model_dump_json() if weather else "",
                budget_json=budget.model_dump_json(),
                errors="; ".join(errors or []),
            ),
            fallback=self._render_markdown(trip, flights, hotels, itinerary, weather, budget, errors or []),
        )
        return markdown, budget

    # -- budget -----------------------------------------------------------
    def estimate_budget(
        self,
        trip: TripInfo,
        flights: list[FlightOption],
        hotels: list[HotelOption],
        itinerary: Itinerary,
    ) -> BudgetBreakdown:
        """Estimate a category budget from the agents' outputs."""
        pax = max(trip.passengers, 1)
        flight_costs = [f.estimated_cost for f in flights if f.estimated_cost]
        flight_total = round(min(flight_costs) * pax, 2) if flight_costs else 0.0

        hotel_prices = [h.price_per_night for h in hotels if h.price_per_night]
        nightly = min(hotel_prices) if hotel_prices else 0.0
        hotel_total = round(nightly * max(trip.duration_days, 1), 2)

        daily = [d.estimated_daily_spend or 0 for d in itinerary.days]
        on_ground = sum(daily) * pax if daily else 0.0
        activities = round(on_ground * 0.5, 2)
        food = round(on_ground * 0.5, 2)

        return BudgetBreakdown(
            currency=trip.currency,
            flights=flight_total,
            hotels=hotel_total,
            activities=activities,
            food=food,
            misc=round((flight_total + hotel_total + on_ground) * 0.08, 2),
        )

    # -- deterministic fallback renderer ---------------------------------
    def _render_markdown(
        self,
        trip: TripInfo,
        flights: list[FlightOption],
        hotels: list[HotelOption],
        itinerary: Itinerary,
        weather: WeatherAdvice | None,
        budget: BudgetBreakdown,
        errors: list[str],
    ) -> str:
        """Build the full plan as markdown without the LLM."""
        dest = trip.destination or "your destination"
        cur = trip.currency
        out: list[str] = [f"# Your {trip.duration_days}-Day Trip to {dest}", ""]
        origin = f" from {trip.origin}" if trip.origin else ""
        out.append(
            f"A {trip.trip_type or 'personalised'} trip{origin} to **{dest}** for "
            f"{trip.passengers} traveller(s) over {trip.duration_days} days."
        )
        out += ["", "## ✈️ Flights", ""]
        if flights:
            out.append("| Airline | Flight | Route | Duration | Est. Cost |")
            out.append("|---|---|---|---|---|")
            for f in flights:
                cost = f"{f.estimated_cost:.0f} {f.currency}" if f.estimated_cost else "—"
                out.append(
                    f"| {f.airline} | {f.flight_number or '—'} | {f.origin} → {f.destination} "
                    f"| {f.duration or '—'} | {cost} |"
                )
        else:
            out.append("_No live flights found. Add a flight API key or search your preferred airline._")

        out += ["", "## 🏨 Hotels", ""]
        if hotels:
            out.append("| Hotel | Category | Rating | Price/night | Location |")
            out.append("|---|---|---|---|---|")
            for h in hotels:
                price = f"{h.price_per_night:.0f} {h.currency}" if h.price_per_night else "—"
                name = f"[{h.name}]({h.booking_link})" if h.booking_link else h.name
                out.append(f"| {name} | {h.category} | {h.rating or '—'} | {price} | {h.location or '—'} |")
        else:
            out.append("_No hotels found. Add a hotel search API key for live options._")

        out += ["", "## 🗺️ Daily Itinerary", ""]
        for d in itinerary.days:
            out.append(f"### Day {d.day} — {d.theme or dest}")
            out.append(f"- **Morning:** {d.morning.title} — {d.morning.description}")
            out.append(f"- **Afternoon:** {d.afternoon.title} — {d.afternoon.description}")
            out.append(f"- **Evening:** {d.evening.title} — {d.evening.description}")
            if d.transportation:
                out.append(f"- **Getting around:** {d.transportation}")
            if d.restaurants:
                out.append(f"- **Eat:** {', '.join(d.restaurants)}")
            if d.attractions:
                out.append(f"- **See:** {', '.join(d.attractions)}")
            if d.estimated_daily_spend:
                out.append(f"- **Est. spend:** {d.estimated_daily_spend:.0f} {cur}/person")
            out.append("")

        out += ["## 💰 Estimated Budget", ""]
        out.append("| Category | Amount |")
        out.append("|---|---|")
        out.append(f"| Flights | {budget.flights:.0f} {cur} |")
        out.append(f"| Hotels | {budget.hotels:.0f} {cur} |")
        out.append(f"| Activities | {budget.activities:.0f} {cur} |")
        out.append(f"| Food | {budget.food:.0f} {cur} |")
        out.append(f"| Misc | {budget.misc:.0f} {cur} |")
        out.append(f"| **Total** | **{budget.total:.0f} {cur}** |")
        if trip.budget:
            delta = trip.budget - budget.total
            verdict = "within" if delta >= 0 else "over"
            out.append("")
            out.append(f"_Estimated total is {verdict} your {trip.budget:.0f} {cur} budget "
                       f"({abs(delta):.0f} {cur} {'to spare' if delta >= 0 else 'above'})._")

        out += ["", "## 🧭 Travel Tips", ""]
        for tip in self._tips(trip):
            out.append(f"- {tip}")

        out += ["", "## 🎒 Packing List", ""]
        for item in self._packing(trip, weather):
            out.append(f"- {item}")

        out += ["", "## 🌤️ Weather Advice", ""]
        if weather:
            hl = f" (highs ~{weather.average_high_c}°C, lows ~{weather.average_low_c}°C)" if weather.average_high_c else ""
            out.append(f"{weather.summary}{hl}")
            for note in weather.packing_notes:
                out.append(f"- {note}")
        else:
            out.append(f"Check a live forecast for {dest} close to departure and pack for the season.")

        if errors:
            out += ["", "> ⚠️ Some data was estimated: " + "; ".join(errors)]
        return "\n".join(out)

    @staticmethod
    def _tips(trip: TripInfo) -> list[str]:
        tips = [
            "Keep digital and paper copies of your passport and bookings.",
            "Notify your bank of travel dates to avoid card blocks.",
            "Buy a local SIM/eSIM or check roaming before you land.",
            "Learn a few local phrases — it goes a long way.",
        ]
        if trip.trip_type == "honeymoon":
            tips.append("Mention you're celebrating — many hotels offer romantic perks.")
        if trip.budget:
            tips.append("Track daily spend against your budget to avoid surprises.")
        return tips

    @staticmethod
    def _packing(trip: TripInfo, weather: WeatherAdvice | None) -> list[str]:
        items = ["Comfortable walking shoes", "Universal power adapter", "Reusable water bottle",
                 "Basic medkit & any prescriptions", "Weather-appropriate clothing"]
        if weather:
            items = weather.packing_notes + items
        if trip.trip_type == "family":
            items.append("Snacks and entertainment for kids")
        return items


__all__ = ["ResponseAgent"]
