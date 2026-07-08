"""Task management endpoints. Creating a task dispatches an async workflow run."""
import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_active_user
from app.core.config import settings
from app.database.session import get_db
from app.models.task import TaskStatus
from app.models.user import User
from app.repositories.workflow_execution_repository import WorkflowExecutionRepository
from app.schemas.common import PaginatedResponse
from app.schemas.task import TaskCreate, TaskRead, TaskStatusRead
from app.services.task_service import TaskService
from app.workers.tasks import run_task_workflow

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: TaskCreate,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> TaskRead:
    service = TaskService(db)
    task = await service.create_task(
        owner_id=user.id,
        repository_id=payload.repository_id,
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
    )
    await db.flush()
    run_task_workflow.delay(str(task.id))
    return TaskRead.model_validate(task)


@router.get("", response_model=PaginatedResponse[TaskRead])
async def list_tasks(
    page: int = 1,
    page_size: int = settings.DEFAULT_PAGE_SIZE,
    status_filter: TaskStatus | None = None,
    repository_id: uuid.UUID | None = None,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[TaskRead]:
    service = TaskService(db)
    page_size = min(page_size, settings.MAX_PAGE_SIZE)
    result = await service.list_for_owner(
        user.id, page=page, page_size=page_size, status=status_filter, repository_id=repository_id
    )
    return PaginatedResponse(
        items=[TaskRead.model_validate(t) for t in result.items],
        total=result.total,
        page=result.page,
        page_size=result.page_size,
        total_pages=result.total_pages,
    )


@router.get("/{task_id}", response_model=TaskRead)
async def get_task(
    task_id: uuid.UUID,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> TaskRead:
    service = TaskService(db)
    task = await service.get_owned_or_404(task_id, user.id)
    return TaskRead.model_validate(task)


@router.get("/{task_id}/status", response_model=TaskStatusRead)
async def get_task_status(
    task_id: uuid.UUID,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> TaskStatusRead:
    service = TaskService(db)
    task = await service.get_owned_or_404(task_id, user.id)

    wf_repo = WorkflowExecutionRepository(db)
    latest = await wf_repo.get_latest_for_task(task_id)

    return TaskStatusRead(
        id=task.id,
        status=task.status,
        current_node=latest.current_node if latest else None,
        node_history=latest.node_history if latest else [],
    )


@router.post("/{task_id}/cancel", response_model=TaskRead)
async def cancel_task(
    task_id: uuid.UUID,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> TaskRead:
    service = TaskService(db)
    task = await service.get_owned_or_404(task_id, user.id)
    task = await service.cancel(task)
    return TaskRead.model_validate(task)
