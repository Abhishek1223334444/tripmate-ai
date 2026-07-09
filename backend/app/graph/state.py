from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class TripMateState(TypedDict, total=False):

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
