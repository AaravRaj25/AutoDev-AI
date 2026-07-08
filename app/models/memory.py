"""Memory model — relational metadata for a memory item whose vector lives in ChromaDB.

We keep a Postgres row per memory item so it can be queried/filtered/paginated
relationally (by user, repo, type, date), while the embedding + similarity
search itself is delegated to ChromaDB via `chroma_id`.
"""
from __future__ import annotations

import enum
import uuid

from sqlalchemy import JSON, ForeignKey, String, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, GUID, TimestampMixin, UUIDPrimaryKeyMixin


class MemoryType(str, enum.Enum):
    TASK_HISTORY = "task_history"
    CODE_HISTORY = "code_history"
    AGENT_MEMORY = "agent_memory"
    CONVERSATION_MEMORY = "conversation_memory"


class Memory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "memories"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    repository_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("repositories.id", ondelete="CASCADE"), nullable=True
    )
    memory_type: Mapped[MemoryType] = mapped_column(
        SAEnum(MemoryType, name="memory_type"), nullable=False
    )
    # The ChromaDB document id that stores the actual embedding + raw text.
    chroma_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    chroma_collection: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    extra_metadata: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    def __repr__(self) -> str:
        return f"<Memory id={self.id} type={self.memory_type}>"
