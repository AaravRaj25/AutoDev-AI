"""Business logic for RAG-powered chat: retrieves memory context, calls the LLM,
and persists both sides of the conversation."""
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.config import settings
from app.models.conversation import Conversation
from app.models.memory import MemoryType
from app.models.message import Message, MessageRole
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository
from app.services.memory_service import MemoryService
from app.utils.llm_client import complete

CHAT_SYSTEM_PROMPT = """You are the AutoDev AI assistant, helping a developer understand \
and work with their codebase. Use the retrieved context below when relevant. If the \
context doesn't answer the question, say so plainly rather than guessing."""


class ChatService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.conversations = ConversationRepository(db)
        self.messages = MessageRepository(db)
        self.memory_service = MemoryService(db)

    async def send_message(
        self,
        owner_id: uuid.UUID,
        conversation_id: uuid.UUID | None,
        repository_id: uuid.UUID | None,
        content: str,
    ) -> tuple[Conversation, Message]:
        conversation = await self._get_or_create_conversation(owner_id, conversation_id, repository_id)

        await self.messages.create(
            conversation_id=conversation.id, role=MessageRole.USER, content=content
        )

        retrieved = await self.memory_service.search(
            owner_id=owner_id,
            query=content,
            memory_type=MemoryType.CONVERSATION_MEMORY,
            repository_id=repository_id,
            top_k=5,
        )
        context_block = "\n\n".join(f"- {r.text}" for r in retrieved) or "(no relevant memory found)"

        history = await self.messages.list_for_conversation(conversation.id)
        history_block = "\n".join(f"{m.role.value}: {m.content}" for m in history[-10:])

        response = await complete(
            system_prompt=CHAT_SYSTEM_PROMPT,
            user_prompt=(
                f"Retrieved context:\n{context_block}\n\n"
                f"Recent conversation:\n{history_block}\n\n"
                f"User: {content}"
            ),
            model=settings.DEFAULT_LLM_MODEL,
            temperature=0.4,
        )

        assistant_message = await self.messages.create(
            conversation_id=conversation.id,
            role=MessageRole.ASSISTANT,
            content=response.content,
            context_used={"retrieved": [r.model_dump(mode="json") for r in retrieved]},
        )

        # Persist this exchange into long-term memory for future retrieval.
        await self.memory_service.add_memory(
            owner_id=owner_id,
            memory_type=MemoryType.CONVERSATION_MEMORY,
            text=f"User asked: {content}\nAssistant answered: {response.content}",
            repository_id=repository_id,
            extra_metadata={"conversation_id": str(conversation.id)},
        )

        return conversation, assistant_message

    async def _get_or_create_conversation(
        self, owner_id: uuid.UUID, conversation_id: uuid.UUID | None, repository_id: uuid.UUID | None
    ) -> Conversation:
        if conversation_id is not None:
            conversation = await self.conversations.get_owned_with_messages(conversation_id, owner_id)
            if conversation is None:
                raise NotFoundError("Conversation", str(conversation_id))
            return conversation

        return await self.conversations.create(
            owner_id=owner_id, repository_id=repository_id, title="New Conversation"
        )

    async def get_owned_or_404(self, conversation_id: uuid.UUID, owner_id: uuid.UUID) -> Conversation:
        conversation = await self.conversations.get_owned_with_messages(conversation_id, owner_id)
        if conversation is None:
            raise NotFoundError("Conversation", str(conversation_id))
        return conversation
