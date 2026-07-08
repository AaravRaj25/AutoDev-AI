"""Chat/conversation request/response schemas."""
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.message import MessageRole


class ChatMessageCreate(BaseModel):
    conversation_id: uuid.UUID | None = None
    repository_id: uuid.UUID | None = None
    content: str


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: MessageRole
    content: str
    context_used: dict | None
    created_at: datetime


class ConversationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    repository_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class ConversationWithMessages(ConversationRead):
    messages: list[MessageRead] = []


class ChatResponse(BaseModel):
    conversation_id: uuid.UUID
    message: MessageRead
