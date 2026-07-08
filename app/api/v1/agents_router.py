"""Agent execution history endpoints (read-only observability into agent runs)."""
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_active_user
from app.database.session import get_db
from app.models.user import User
from app.repositories.agent_run_repository import AgentRunRepository
from app.schemas.agent import AgentRunRead
from app.services.task_service import TaskService

router = APIRouter(prefix="/agents", tags=["agents"])


@router.get("/runs/{task_id}", response_model=list[AgentRunRead])
async def list_agent_runs_for_task(
    task_id: uuid.UUID,
    user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[AgentRunRead]:
    # Ensure the task belongs to the caller before exposing its agent runs.
    task_service = TaskService(db)
    task = await task_service.get_owned_or_404(task_id, user.id)

    agent_run_repo = AgentRunRepository(db)
    runs = await agent_run_repo.list_for_task(task.id)
    return [AgentRunRead.model_validate(r) for r in runs]
