"""Conversation repository.

Encapsulates all persistence queries behind a small, testable interface so the
API layer never touches the ORM directly. Business logic stays out of route
handlers.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.database.models import Conversation, Message
from app.utils.errors import NotFoundError


class ConversationRepository:
    """CRUD operations for conversations and messages."""

    def __init__(self, session: Session) -> None:
        self._db = session

    def create(self, title: str = "New trip") -> Conversation:
        """Create and persist a new conversation."""
        convo = Conversation(title=title)
        self._db.add(convo)
        self._db.flush()
        return convo

    def get(self, conversation_id: str) -> Conversation:
        """Return a conversation with its messages, or raise ``NotFoundError``."""
        stmt = (
            select(Conversation)
            .where(Conversation.id == conversation_id)
            .options(selectinload(Conversation.messages))
        )
        convo = self._db.execute(stmt).scalar_one_or_none()
        if convo is None:
            raise NotFoundError(f"Conversation {conversation_id} not found.")
        return convo

    def get_or_create(self, conversation_id: str | None) -> Conversation:
        """Return an existing conversation or create a fresh one."""
        if conversation_id:
            return self.get(conversation_id)
        return self.create()

    def list(self, limit: int = 50) -> list[Conversation]:
        """Return recent conversations (newest first) with messages loaded."""
        stmt = (
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .order_by(Conversation.updated_at.desc())
            .limit(limit)
        )
        return list(self._db.execute(stmt).scalars().all())

    def add_message(
        self,
        conversation: Conversation,
        role: str,
        content: str,
        payload: dict[str, Any] | None = None,
    ) -> Message:
        """Append a message to a conversation."""
        message = Message(conversation_id=conversation.id, role=role, content=content, payload=payload)
        self._db.add(message)
        self._db.flush()
        return message

    def set_title(self, conversation: Conversation, title: str) -> None:
        """Update the conversation title (first user message, truncated)."""
        conversation.title = title[:200]
        self._db.flush()

    def delete(self, conversation_id: str) -> None:
        """Delete a conversation and its messages."""
        result = self._db.execute(delete(Conversation).where(Conversation.id == conversation_id))
        if result.rowcount == 0:
            raise NotFoundError(f"Conversation {conversation_id} not found.")

    def history_as_dicts(self, conversation: Conversation) -> list[dict[str, str]]:
        """Return message history as ``{"role", "content"}`` dicts for the graph."""
        return [{"role": m.role, "content": m.content} for m in conversation.messages]


__all__ = ["ConversationRepository"]
