"""Business logic for long-term memory: dual-writes Postgres metadata + ChromaDB vectors."""
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.memory.chroma_client import ChromaMemoryClient, get_chroma_client
from app.models.memory import Memory, MemoryType
from app.repositories.base import PageResult
from app.repositories.memory_repository import MemoryRepository
from app.schemas.memory import MemorySearchResult


class MemoryService:
    def __init__(self, db: AsyncSession, chroma: ChromaMemoryClient | None = None):
        self.db = db
        self.memories = MemoryRepository(db)
        self.chroma = chroma or get_chroma_client()

    async def add_memory(
        self,
        owner_id: uuid.UUID,
        memory_type: MemoryType,
        text: str,
        repository_id: uuid.UUID | None,
        extra_metadata: dict,
    ) -> Memory:
        chroma_metadata = {
            "owner_id": str(owner_id),
            "repository_id": str(repository_id) if repository_id else "",
            **{k: str(v) for k, v in extra_metadata.items()},
        }
        chroma_id = self.chroma.add_memory(
            memory_type=memory_type.value, text=text, metadata=chroma_metadata
        )
        return await self.memories.create(
            owner_id=owner_id,
            repository_id=repository_id,
            memory_type=memory_type,
            chroma_id=chroma_id,
            chroma_collection=memory_type.value,
            summary=text[:500],
            extra_metadata=extra_metadata,
        )

    async def search(
        self,
        owner_id: uuid.UUID,
        query: str,
        memory_type: MemoryType | None,
        repository_id: uuid.UUID | None,
        top_k: int,
    ) -> list[MemorySearchResult]:
        where: dict = {"owner_id": str(owner_id)}
        if repository_id is not None:
            where["repository_id"] = str(repository_id)

        types_to_search = [memory_type] if memory_type else list(MemoryType)
        results: list[MemorySearchResult] = []
        for mtype in types_to_search:
            matches = self.chroma.query(
                memory_type=mtype.value, query_text=query, top_k=top_k, where=where
            )
            for m in matches:
                results.append(
                    MemorySearchResult(
                        chroma_id=m["chroma_id"],
                        text=m["text"],
                        distance=m["distance"],
                        metadata=m["metadata"],
                    )
                )

        results.sort(key=lambda r: r.distance)
        return results[:top_k]

    async def list_for_owner(
        self,
        owner_id: uuid.UUID,
        page: int,
        page_size: int,
        memory_type: MemoryType | None,
        repository_id: uuid.UUID | None,
    ) -> PageResult[Memory]:
        return await self.memories.list_for_owner(
            owner_id,
            page=page,
            page_size=page_size,
            memory_type=memory_type,
            repository_id=repository_id,
        )
