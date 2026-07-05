"""End-to-end tests for the LangGraph workflow (offline)."""

from __future__ import annotations

from datetime import date

import pytest

from app.graph.workflow import TravelPlannerGraph


@pytest.mark.asyncio
async def test_workflow_plans_full_trip(container):
    """A clear request runs the full pipeline and yields a markdown plan."""
    graph = TravelPlannerGraph(container)
    state = await graph.run(
        user_message="Plan a 4 day trip to Tokyo with a budget of $2000",
        conversation_id="test-1",
        today=date(2026, 7, 5).isoformat(),
    )

    assert state["trip_info"]["destination"] == "Tokyo"
    assert state["itinerary"] is not None
    assert len(state["itinerary"]["days"]) == 4
    assert state["flights"] and state["hotels"]
    assert state["budget"]["currency"] == "USD"
    assert "## 🗺️ Daily Itinerary" in state["final_response"]
    assert "total_ms" in state["metadata"]


@pytest.mark.asyncio
async def test_workflow_asks_for_clarification(container):
    """A vague request routes to the clarification node instead of planning."""
    graph = TravelPlannerGraph(container)
    state = await graph.run(
        user_message="hello there",
        conversation_id="test-2",
        today=date(2026, 7, 5).isoformat(),
    )

    assert state["final_response"]
    assert "where" in state["final_response"].lower()
    # Clarification path should not produce an itinerary.
    assert not state.get("itinerary")


@pytest.mark.asyncio
async def test_workflow_metadata_records_timings(container):
    """Node timings are captured in run metadata."""
    graph = TravelPlannerGraph(container)
    state = await graph.run("5 day trip to Paris", "test-3", date(2026, 7, 5).isoformat())
    timings = state["metadata"].get("timings_ms", {})
    assert "parse" in timings and "response" in timings
