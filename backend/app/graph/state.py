"""LangGraph state definition for the travel-planning workflow.

The state is a ``TypedDict`` flowing through every node. Nodes return *partial*
updates which LangGraph merges into the running state. ``errors`` and
``messages`` use an additive reducer so contributions accumulate across nodes
instead of overwriting one another.
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class TripMateState(TypedDict, total=False):
    """Shared state passed between graph nodes.

    Attributes:
        conversation_id: Owning conversation (for persistence/continuation).
        user_message: The raw message that triggered this run.
        today: ISO date string used for relative-date resolution.
        messages: Running conversation history as ``{"role", "content"}`` dicts.
        trip_info: Structured :class:`TripInfo` as a dict.
        flights: List of :class:`FlightOption` dicts.
        hotels: List of :class:`HotelOption` dicts.
        itinerary: :class:`Itinerary` as a dict.
        weather: :class:`WeatherAdvice` as a dict (optional).
        budget: :class:`BudgetBreakdown` as a dict.
        final_response: Final markdown answer from the response agent.
        errors: Non-fatal errors accumulated during the run.
        metadata: Timing/model/run metadata.
    """

    conversation_id: str
    user_message: str
    today: str
    messages: Annotated[list[dict[str, Any]], operator.add]
    trip_info: dict[str, Any] | None
    flights: list[dict[str, Any]]
    hotels: list[dict[str, Any]]
    itinerary: dict[str, Any] | None
    weather: dict[str, Any] | None
    budget: dict[str, Any] | None
    final_response: str
    errors: Annotated[list[str], operator.add]
    metadata: dict[str, Any]


def initial_state(user_message: str, conversation_id: str, today: str, history: list[dict[str, Any]] | None = None) -> TripMateState:
    """Build a fresh state for a new graph run."""
    return TripMateState(
        conversation_id=conversation_id,
        user_message=user_message,
        today=today,
        messages=list(history or []),
        trip_info=None,
        flights=[],
        hotels=[],
        itinerary=None,
        weather=None,
        budget=None,
        final_response="",
        errors=[],
        metadata={},
    )


__all__ = ["TripMateState", "initial_state"]
