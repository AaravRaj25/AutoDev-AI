"""Chat endpoints (RAG-powered)."""
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_active_user
from app.core.config import settings
from app.database.session import get_db
from app.models.user import User
from app.schemas.chat import ChatMessageCreate, ChatResponse, ConversationWithMessages, MessageRead
from app.schemas.common import PaginatedResponse
from app.services.chat_service import ChatService
from app.repositories.conversation_repository import ConversationRepository
from app.schemas.chat import ConversationRead
from app.utils.rate_limit import chat_rate_limiter

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/messages", response_model=ChatResponse, dependencies=[Depends(chat_rate_limiter)])
async def send_message(
    payload: ChatMessageCreate,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> ChatResponse:
    service = ChatService(db)
    conversation, message = await service.send_message(
        owner_id=user.id,
        conversation_id=payload.conversation_id,
        repository_id=payload.repository_id,
        content=payload.content,
    )
    return ChatResponse(conversation_id=conversation.id, message=MessageRead.model_validate(message))


@router.get("/conversations", response_model=PaginatedResponse[ConversationRead])
async def list_conversations(
    page: int = 1,
    page_size: int = settings.DEFAULT_PAGE_SIZE,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[ConversationRead]:
    repo = ConversationRepository(db)
    page_size = min(page_size, settings.MAX_PAGE_SIZE)
    result = await repo.list_for_owner(user.id, page=page, page_size=page_size)
    return PaginatedResponse(
        items=[ConversationRead.model_validate(c) for c in result.items],
        total=result.total,
        page=result.page,
        page_size=result.page_size,
        total_pages=result.total_pages,
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationWithMessages)
async def get_conversation(
    conversation_id: uuid.UUID,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> ConversationWithMessages:
    service = ChatService(db)
    conversation = await service.get_owned_or_404(conversation_id, user.id)
    return ConversationWithMessages.model_validate(conversation)
