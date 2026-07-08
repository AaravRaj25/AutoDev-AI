"""Memory request/response schemas."""
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.memory import MemoryType


class MemoryCreate(BaseModel):
    memory_type: MemoryType
    text: str
    repository_id: uuid.UUID | None = None
    extra_metadata: dict = {}


class MemoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    memory_type: MemoryType
    repository_id: uuid.UUID | None
    summary: str
    extra_metadata: dict
    created_at: datetime


class MemorySearchRequest(BaseModel):
    query: str
    memory_type: MemoryType | None = None
    repository_id: uuid.UUID | None = None
    top_k: int = 5


class MemorySearchResult(BaseModel):
    chroma_id: str
    text: str
    distance: float
    metadata: dict
