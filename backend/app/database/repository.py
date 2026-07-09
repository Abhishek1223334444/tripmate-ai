from __future__ import annotations

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.database.models import Conversation, Message
from app.utils.errors import NotFoundError


class ConversationRepository:

    def __init__(self, session: Session) -> None:
        self._db = session

    def create(self, title: str = "New trip") -> Conversation:
        convo = Conversation(title=title)
        self._db.add(convo)
        self._db.flush()
        return convo

    def get(self, conversation_id: str) -> Conversation:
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
        if conversation_id:
            return self.get(conversation_id)
        return self.create()

    def list(self, limit: int = 50) -> list[Conversation]:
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
        message = Message(conversation_id=conversation.id, role=role, content=content, payload=payload)
        self._db.add(message)
        self._db.flush()
        return message

    def set_title(self, conversation: Conversation, title: str) -> None:
        conversation.title = title[:200]
        self._db.flush()

    def delete(self, conversation_id: str) -> None:
        result = self._db.execute(delete(Conversation).where(Conversation.id == conversation_id))
        if result.rowcount == 0:
            raise NotFoundError(f"Conversation {conversation_id} not found.")

    def history_as_dicts(self, conversation: Conversation) -> list[dict[str, str]]:
        return [{"role": m.role, "content": m.content} for m in conversation.messages]


__all__ = ["ConversationRepository"]
