"""Data access for WorkflowExecution."""
import uuid

from sqlalchemy import select

from app.models.workflow_execution import WorkflowExecution
from app.repositories.base import BaseRepository


class WorkflowExecutionRepository(BaseRepository[WorkflowExecution]):
    model = WorkflowExecution

    async def list_for_task(self, task_id: uuid.UUID) -> list[WorkflowExecution]:
        result = await self.db.execute(
            select(WorkflowExecution)
            .where(WorkflowExecution.task_id == task_id)
            .order_by(WorkflowExecution.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_latest_for_task(self, task_id: uuid.UUID) -> WorkflowExecution | None:
        result = await self.db.execute(
            select(WorkflowExecution)
            .where(WorkflowExecution.task_id == task_id)
            .order_by(WorkflowExecution.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()
