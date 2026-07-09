from __future__ import annotations

from app.graph.state import TripMateState
from app.schemas.trip import TripInfo

# Route labels used as conditional-edge targets in the graph.
ROUTE_PLAN = "plan"
ROUTE_CLARIFY = "clarify"


def route_after_parse(state: TripMateState) -> str:
    trip = TripInfo.model_validate(state.get("trip_info") or {})
    return ROUTE_PLAN if trip.is_actionable else ROUTE_CLARIFY


__all__ = ["route_after_parse", "ROUTE_PLAN", "ROUTE_CLARIFY"]
