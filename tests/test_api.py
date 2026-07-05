"""Tests for the FastAPI endpoints (offline, SQLite)."""

from __future__ import annotations


def test_health(client):
    """Health endpoint reports configuration + DB connectivity."""
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database_connected"] is True
    assert body["llm_configured"] is False  # no key in tests


def test_new_chat_creates_conversation(client):
    """POST /new-chat returns a fresh conversation id."""
    res = client.post("/api/new-chat")
    assert res.status_code == 200
    assert res.json()["conversation_id"]


def test_chat_flow_and_history(client):
    """A chat turn is persisted and retrievable via history."""
    res = client.post("/api/chat", json={"message": "Plan a 3 day trip to Rome, budget $1500"})
    assert res.status_code == 200
    data = res.json()
    cid = data["conversation_id"]
    assert data["reply"]
    assert data["itinerary"] and len(data["itinerary"]["days"]) == 3

    # Continue the same conversation.
    res2 = client.post("/api/chat", json={"message": "Make it more budget friendly", "conversation_id": cid})
    assert res2.status_code == 200
    assert res2.json()["conversation_id"] == cid

    # History list + detail.
    lst = client.get("/api/history").json()
    assert any(c["id"] == cid for c in lst)
    detail = client.get(f"/api/history/{cid}").json()
    assert len(detail["messages"]) == 4  # 2 user + 2 assistant


def test_delete_conversation(client):
    """A conversation can be deleted and is then not found."""
    cid = client.post("/api/chat", json={"message": "2 day trip to Lisbon"}).json()["conversation_id"]
    assert client.delete(f"/api/history/{cid}").status_code == 204
    assert client.get(f"/api/history/{cid}").status_code == 404


def test_empty_message_rejected(client):
    """Empty messages are rejected by request validation."""
    res = client.post("/api/chat", json={"message": "   "})
    assert res.status_code in (400, 422)


def test_missing_conversation_returns_404(client):
    """Fetching an unknown conversation returns a structured 404."""
    res = client.get("/api/history/does-not-exist")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "not_found"
