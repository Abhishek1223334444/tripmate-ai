"""Pydantic v2 domain schemas for trip planning.

These models are the contract shared between agents, the LangGraph state, the
API layer, and the LLM structured-output calls. Keeping them in one place means
a single source of truth for validation.
"""

from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class TripInfo(BaseModel):
    """Structured trip request extracted from free-form user text."""

    model_config = ConfigDict(extra="ignore")

    origin: Optional[str] = Field(default=None, description="Departure city/airport.")
    destination: Optional[str] = Field(default=None, description="Destination city/country.")
    start_date: Optional[date] = Field(default=None, description="Trip start date.")
    end_date: Optional[date] = Field(default=None, description="Trip end date.")
    duration_days: int = Field(default=5, ge=1, le=60, description="Number of days.")
    passengers: int = Field(default=1, ge=1, le=20, description="Traveller count.")
    budget: Optional[float] = Field(default=None, ge=0, description="Total budget.")
    currency: str = Field(default="USD", description="ISO-4217 currency code.")
    trip_type: Optional[str] = Field(
        default=None, description="e.g. honeymoon, family, solo, business, adventure."
    )
    interests: list[str] = Field(default_factory=list, description="Traveller interests.")
    notes: Optional[str] = Field(default=None, description="Any extra context.")

    @property
    def is_actionable(self) -> bool:
        """True when at least a destination is known — enough to plan."""
        return bool(self.destination)


class FlightOption(BaseModel):
    """A single flight suggestion returned by the flight agent."""

    airline: str
    flight_number: Optional[str] = None
    origin: str
    destination: str
    departure: Optional[str] = Field(default=None, description="ISO departure datetime/date.")
    arrival: Optional[str] = Field(default=None, description="ISO arrival datetime/date.")
    duration: Optional[str] = Field(default=None, description="Human-readable duration.")
    stops: int = Field(default=0, ge=0)
    estimated_cost: Optional[float] = Field(default=None, ge=0)
    currency: str = "USD"
    confidence: float = Field(default=0.5, ge=0, le=1, description="Model confidence 0–1.")
    booking_hint: Optional[str] = None


class HotelOption(BaseModel):
    """A single hotel suggestion returned by the hotel agent."""

    name: str
    category: str = Field(default="mid-range", description="budget | mid-range | luxury | family.")
    price_per_night: Optional[float] = Field(default=None, ge=0)
    currency: str = "USD"
    rating: Optional[float] = Field(default=None, ge=0, le=5)
    location: Optional[str] = None
    booking_link: Optional[str] = None
    summary: Optional[str] = None


class ItinerarySlot(BaseModel):
    """A part-of-day plan entry."""

    title: str
    description: str
    estimated_cost: Optional[float] = Field(default=None, ge=0)


class ItineraryDay(BaseModel):
    """A single day of the itinerary."""

    day: int = Field(ge=1)
    theme: Optional[str] = None
    morning: ItinerarySlot
    afternoon: ItinerarySlot
    evening: ItinerarySlot
    transportation: Optional[str] = None
    restaurants: list[str] = Field(default_factory=list)
    attractions: list[str] = Field(default_factory=list)
    tips: list[str] = Field(default_factory=list)
    estimated_daily_spend: Optional[float] = Field(default=None, ge=0)


class Itinerary(BaseModel):
    """A full multi-day itinerary."""

    destination: str
    days: list[ItineraryDay] = Field(default_factory=list)
    total_estimated_spend: Optional[float] = Field(default=None, ge=0)


class FlightOptions(BaseModel):
    """Wrapper so the LLM can return a list via structured output."""

    options: list[FlightOption] = Field(default_factory=list)


class HotelOptions(BaseModel):
    """Wrapper so the LLM can return a list via structured output."""

    options: list[HotelOption] = Field(default_factory=list)


class WeatherAdvice(BaseModel):
    """Weather summary for the destination during the trip."""

    summary: str
    average_high_c: Optional[float] = None
    average_low_c: Optional[float] = None
    packing_notes: list[str] = Field(default_factory=list)


class BudgetBreakdown(BaseModel):
    """Estimated budget split across categories."""

    currency: str = "USD"
    flights: float = 0.0
    hotels: float = 0.0
    activities: float = 0.0
    food: float = 0.0
    misc: float = 0.0

    @property
    def total(self) -> float:
        """Sum of all categories."""
        return round(self.flights + self.hotels + self.activities + self.food + self.misc, 2)


__all__ = [
    "TripInfo",
    "FlightOption",
    "HotelOption",
    "ItinerarySlot",
    "ItineraryDay",
    "Itinerary",
    "FlightOptions",
    "HotelOptions",
    "WeatherAdvice",
    "BudgetBreakdown",
]
