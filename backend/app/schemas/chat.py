"""API request/response schemas for the chat and history endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    """Incoming chat message.

    A ``conversation_id`` continues an existing conversation; omitting it (or
    calling ``/new-chat`` first) starts a fresh one.
    """

    message: str = Field(min_length=1, max_length=4000, description="User's travel request.")
    conversation_id: Optional[str] = Field(default=None, description="Existing conversation id.")


class MessageOut(BaseModel):
    """A single stored message."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    role: str
    content: str
    created_at: datetime


class ChatResponse(BaseModel):
    """Assistant reply plus structured agent artifacts and run metadata."""

    conversation_id: str
    reply: str = Field(description="Final markdown answer from the response agent.")
    trip_info: Optional[dict[str, Any]] = None
    flights: list[dict[str, Any]] = Field(default_factory=list)
    hotels: list[dict[str, Any]] = Field(default_factory=list)
    itinerary: Optional[dict[str, Any]] = None
    errors: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class NewChatResponse(BaseModel):
    """Response for creating a fresh conversation."""

    conversation_id: str
    created_at: datetime


class ConversationSummary(BaseModel):
    """Lightweight conversation entry for the history list."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int = 0


class ConversationDetail(BaseModel):
    """Full conversation with all messages."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[MessageOut] = Field(default_factory=list)


class HealthResponse(BaseModel):
    """Service health payload."""

    status: str = "ok"
    version: str
    llm_configured: bool
    flight_api_configured: bool
    hotel_api_configured: bool
    database_connected: bool


__all__ = [
    "ChatRequest",
    "ChatResponse",
    "MessageOut",
    "NewChatResponse",
    "ConversationSummary",
    "ConversationDetail",
    "HealthResponse",
]
