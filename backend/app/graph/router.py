"""Conditional routing for the workflow.

Keeps branching logic out of the node bodies. After parsing, we either proceed
with the full planning pipeline (destination known) or short-circuit to a
clarification response (destination unknown).
"""

from __future__ import annotations

from app.graph.state import TripMateState
from app.schemas.trip import TripInfo

# Route labels used as conditional-edge targets in the graph.
ROUTE_PLAN = "plan"
ROUTE_CLARIFY = "clarify"


def route_after_parse(state: TripMateState) -> str:
    """Decide whether the request is actionable enough to plan.

    Returns ``ROUTE_PLAN`` when a destination is known, otherwise
    ``ROUTE_CLARIFY`` to ask the user for more detail.
    """
    trip = TripInfo.model_validate(state.get("trip_info") or {})
    return ROUTE_PLAN if trip.is_actionable else ROUTE_CLARIFY


__all__ = ["route_after_parse", "ROUTE_PLAN", "ROUTE_CLARIFY"]
