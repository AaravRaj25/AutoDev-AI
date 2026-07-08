"""Data access for Conversation."""
import uuid

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models.conversation import Conversation
from app.repositories.base import BaseRepository, PageResult


class ConversationRepository(BaseRepository[Conversation]):
    model = Conversation

    async def list_for_owner(
        self, owner_id: uuid.UUID, page: int = 1, page_size: int = 20
    ) -> PageResult[Conversation]:
        stmt = (
            select(Conversation)
            .where(Conversation.owner_id == owner_id)
            .order_by(Conversation.updated_at.desc())
        )
        return await self.paginate(stmt, page=page, page_size=page_size)

    async def get_owned_with_messages(
        self, conversation_id: uuid.UUID, owner_id: uuid.UUID
    ) -> Conversation | None:
        result = await self.db.execute(
            select(Conversation)
            .options(selectinload(Conversation.messages))
            .where(Conversation.id == conversation_id, Conversation.owner_id == owner_id)
        )
        return result.scalar_one_or_none()
