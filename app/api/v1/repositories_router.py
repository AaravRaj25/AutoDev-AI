"""Repository management endpoints."""
import uuid

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_active_user
from app.core.config import settings
from app.database.session import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.repository import RepositoryCreateFromGithub, RepositoryRead
from app.services.repository_service import RepositoryService

router = APIRouter(prefix="/repositories", tags=["repositories"])


@router.post("/github", response_model=RepositoryRead, status_code=status.HTTP_201_CREATED)
async def create_from_github(
    payload: RepositoryCreateFromGithub,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> RepositoryRead:
    service = RepositoryService(db)
    repo = await service.create_from_github(
        owner_id=user.id, name=payload.name, github_url=payload.github_url, description=payload.description
    )
    return RepositoryRead.model_validate(repo)


@router.post("/upload", response_model=RepositoryRead, status_code=status.HTTP_201_CREATED)
async def create_from_upload(
    name: str = Form(...),
    description: str | None = Form(None),
    file: UploadFile = File(..., description="A .zip archive of the repository"),
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> RepositoryRead:
    service = RepositoryService(db)
    repo = await service.create_from_upload(owner_id=user.id, name=name, file=file, description=description)
    return RepositoryRead.model_validate(repo)


@router.get("", response_model=PaginatedResponse[RepositoryRead])
async def list_repositories(
    page: int = 1,
    page_size: int = settings.DEFAULT_PAGE_SIZE,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[RepositoryRead]:
    service = RepositoryService(db)
    page_size = min(page_size, settings.MAX_PAGE_SIZE)
    result = await service.list_for_owner(user.id, page=page, page_size=page_size)
    return PaginatedResponse(
        items=[RepositoryRead.model_validate(r) for r in result.items],
        total=result.total,
        page=result.page,
        page_size=result.page_size,
        total_pages=result.total_pages,
    )


@router.get("/{repository_id}", response_model=RepositoryRead)
async def get_repository(
    repository_id: uuid.UUID,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> RepositoryRead:
    service = RepositoryService(db)
    repo = await service.get_owned_or_404(repository_id, user.id)
    return RepositoryRead.model_validate(repo)


@router.delete("/{repository_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_repository(
    repository_id: uuid.UUID,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    service = RepositoryService(db)
    repo = await service.get_owned_or_404(repository_id, user.id)
    await service.delete(repo)
