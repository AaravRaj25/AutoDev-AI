"""Data access for Task."""
import uuid

from sqlalchemy import select

from app.models.task import Task, TaskStatus
from app.repositories.base import BaseRepository, PageResult


class TaskRepository(BaseRepository[Task]):
    model = Task

    async def list_for_owner(
        self,
        owner_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        status: TaskStatus | None = None,
        repository_id: uuid.UUID | None = None,
    ) -> PageResult[Task]:
        stmt = select(Task).where(Task.owner_id == owner_id)
        if status is not None:
            stmt = stmt.where(Task.status == status)
        if repository_id is not None:
            stmt = stmt.where(Task.repository_id == repository_id)
        stmt = stmt.order_by(Task.created_at.desc())
        return await self.paginate(stmt, page=page, page_size=page_size)

    async def get_owned(self, task_id: uuid.UUID, owner_id: uuid.UUID) -> Task | None:
        result = await self.db.execute(
            select(Task).where(Task.id == task_id, Task.owner_id == owner_id)
        )
        return result.scalar_one_or_none()
