"""Long-term memory endpoints (ChromaDB-backed)."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_active_user
from app.core.config import settings
from app.database.session import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.memory import MemoryCreate, MemoryRead, MemorySearchRequest, MemorySearchResult
from app.services.memory_service import MemoryService

router = APIRouter(prefix="/memory", tags=["memory"])


@router.post("", response_model=MemoryRead, status_code=201)
async def create_memory(
    payload: MemoryCreate,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> MemoryRead:
    service = MemoryService(db)
    memory = await service.add_memory(
        owner_id=user.id,
        memory_type=payload.memory_type,
        text=payload.text,
        repository_id=payload.repository_id,
        extra_metadata=payload.extra_metadata,
    )
    return MemoryRead.model_validate(memory)


@router.post("/search", response_model=list[MemorySearchResult])
async def search_memory(
    payload: MemorySearchRequest,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[MemorySearchResult]:
    service = MemoryService(db)
    return await service.search(
        owner_id=user.id,
        query=payload.query,
        memory_type=payload.memory_type,
        repository_id=payload.repository_id,
        top_k=payload.top_k,
    )


@router.get("", response_model=PaginatedResponse[MemoryRead])
async def list_memory(
    page: int = 1,
    page_size: int = settings.DEFAULT_PAGE_SIZE,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[MemoryRead]:
    service = MemoryService(db)
    page_size = min(page_size, settings.MAX_PAGE_SIZE)
    result = await service.list_for_owner(
        user.id, page=page, page_size=page_size, memory_type=None, repository_id=None
    )
    return PaginatedResponse(
        items=[MemoryRead.model_validate(m) for m in result.items],
        total=result.total,
        page=result.page,
        page_size=result.page_size,
        total_pages=result.total_pages,
    )
