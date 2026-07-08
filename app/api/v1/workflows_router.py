"""Workflow monitoring endpoints."""
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_active_user
from app.database.session import get_db
from app.models.user import User
from app.repositories.workflow_execution_repository import WorkflowExecutionRepository
from app.schemas.workflow import WorkflowExecutionDetail, WorkflowExecutionRead
from app.services.task_service import TaskService

router = APIRouter(prefix="/workflows", tags=["workflows"])


@router.get("/task/{task_id}", response_model=list[WorkflowExecutionRead])
async def list_workflow_executions(
    task_id: uuid.UUID,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[WorkflowExecutionRead]:
    task_service = TaskService(db)
    task = await task_service.get_owned_or_404(task_id, user.id)

    wf_repo = WorkflowExecutionRepository(db)
    executions = await wf_repo.list_for_task(task.id)
    return [WorkflowExecutionRead.model_validate(e) for e in executions]


@router.get("/{workflow_execution_id}", response_model=WorkflowExecutionDetail)
async def get_workflow_execution(
    workflow_execution_id: uuid.UUID,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> WorkflowExecutionDetail:
    wf_repo = WorkflowExecutionRepository(db)
    execution = await wf_repo.get_by_id(workflow_execution_id)
    if execution is None:
        from app.core.exceptions import NotFoundError

        raise NotFoundError("WorkflowExecution", str(workflow_execution_id))

    # Ownership check via the parent task.
    task_service = TaskService(db)
    await task_service.get_owned_or_404(execution.task_id, user.id)

    return WorkflowExecutionDetail.model_validate(execution)
