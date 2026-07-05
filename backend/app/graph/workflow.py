"""LangGraph workflow assembly.

Wires the nodes into the pipeline:

    START → parse_trip → (route) ─ plan ──▶ flights → hotels → itinerary → response → END
                                └ clarify ─▶ clarify ─────────────────────────────────▶ END

The compiled graph is created once per :class:`Container` and reused across
requests. ``run_workflow`` is the single entry point used by the API layer.
"""

from __future__ import annotations

import time

from langgraph.graph import END, START, StateGraph

from app.container import Container
from app.graph.nodes import GraphNodes
from app.graph.router import ROUTE_CLARIFY, ROUTE_PLAN, route_after_parse
from app.graph.state import TripMateState, initial_state
from app.utils.logging import get_logger

logger = get_logger(__name__)


def build_workflow(container: Container):
    """Build and compile the LangGraph state machine for ``container``."""
    nodes = GraphNodes(container)
    graph: StateGraph = StateGraph(TripMateState)

    graph.add_node("parse_trip", nodes.parse_trip)
    graph.add_node("flights", nodes.find_flights)
    graph.add_node("hotels", nodes.find_hotels)
    graph.add_node("itinerary", nodes.build_itinerary)
    graph.add_node("response", nodes.compose_response)
    graph.add_node("clarify", nodes.handle_unclear)

    graph.add_edge(START, "parse_trip")
    graph.add_conditional_edges(
        "parse_trip",
        route_after_parse,
        {ROUTE_PLAN: "flights", ROUTE_CLARIFY: "clarify"},
    )
    graph.add_edge("flights", "hotels")
    graph.add_edge("hotels", "itinerary")
    graph.add_edge("itinerary", "response")
    graph.add_edge("response", END)
    graph.add_edge("clarify", END)

    return graph.compile()


class TravelPlannerGraph:
    """Compiled-graph wrapper providing a clean async run interface."""

    def __init__(self, container: Container) -> None:
        self._container = container
        self._graph = build_workflow(container)

    async def run(
        self,
        user_message: str,
        conversation_id: str,
        today: str,
        history: list[dict] | None = None,
    ) -> TripMateState:
        """Execute the full workflow and return the terminal state."""
        state = initial_state(user_message, conversation_id, today, history)
        start = time.perf_counter()
        result: TripMateState = await self._graph.ainvoke(state)
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        meta = dict(result.get("metadata") or {})
        meta["total_ms"] = elapsed
        meta["model"] = self._container.settings.groq_model if self._container.settings.has_llm else "fallback"
        result["metadata"] = meta
        logger.info(
            "workflow_complete",
            extra={"conversation_id": conversation_id, "total_ms": elapsed, "errors": len(result.get("errors", []))},
        )
        return result


__all__ = ["build_workflow", "TravelPlannerGraph"]
