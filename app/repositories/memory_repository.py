"""Data access for Memory metadata rows (vectors live in ChromaDB)."""
import uuid

from sqlalchemy import select

from app.models.memory import Memory, MemoryType
from app.repositories.base import BaseRepository, PageResult


class MemoryRepository(BaseRepository[Memory]):
    model = Memory

    async def list_for_owner(
        self,
        owner_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        memory_type: MemoryType | None = None,
        repository_id: uuid.UUID | None = None,
    ) -> PageResult[Memory]:
        stmt = select(Memory).where(Memory.owner_id == owner_id)
        if memory_type is not None:
            stmt = stmt.where(Memory.memory_type == memory_type)
        if repository_id is not None:
            stmt = stmt.where(Memory.repository_id == repository_id)
        stmt = stmt.order_by(Memory.created_at.desc())
        return await self.paginate(stmt, page=page, page_size=page_size)
