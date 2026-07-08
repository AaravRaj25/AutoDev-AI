"""Celery tasks. Each task opens its own async DB session since it runs in a
separate worker process from the FastAPI app."""
import asyncio
import uuid

from app.core.logging import configure_logging, get_logger
from app.database.session import AsyncSessionLocal
from app.models.task import Task, TaskStatus
from app.repositories.task_repository import TaskRepository
from app.services.workflow_service import WorkflowService
from app.workers.celery_app import celery_app

configure_logging()
logger = get_logger(__name__)


async def _run_workflow_async(task_id: str) -> None:
    async with AsyncSessionLocal() as db:
        task_repo = TaskRepository(db)
        task: Task | None = await task_repo.get_by_id(uuid.UUID(task_id))
        if task is None:
            logger.error("workflow_task_not_found", task_id=task_id)
            return
        try:
            workflow_service = WorkflowService(db)
            await workflow_service.run_task_workflow(task)
            await db.commit()
        except Exception:
            await db.rollback()
            await task_repo.update(task, status=TaskStatus.FAILED, error_message="Unhandled worker error")
            await db.commit()
            raise


@celery_app.task(name="autodev.run_task_workflow", bind=True, max_retries=0)
def run_task_workflow(self, task_id: str) -> None:
    """Entry point invoked via `run_task_workflow.delay(task_id)` from the API layer."""
    logger.info("workflow_task_dispatched", task_id=task_id)
    asyncio.run(_run_workflow_async(task_id))
