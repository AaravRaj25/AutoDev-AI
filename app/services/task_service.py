"""Business logic for Task creation, retrieval, and triggering workflow execution."""
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.task import Task, TaskPriority, TaskStatus
from app.repositories.base import PageResult
from app.repositories.repository_repository import RepositoryRepository
from app.repositories.task_repository import TaskRepository


class TaskService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.tasks = TaskRepository(db)
        self.repos = RepositoryRepository(db)

    async def create_task(
        self,
        owner_id: uuid.UUID,
        repository_id: uuid.UUID,
        title: str,
        description: str,
        priority: TaskPriority,
    ) -> Task:
        repo = await self.repos.get_owned(repository_id, owner_id)
        if repo is None:
            raise NotFoundError("Repository", str(repository_id))

        task = await self.tasks.create(
            owner_id=owner_id,
            repository_id=repository_id,
            title=title,
            description=description,
            priority=priority,
            status=TaskStatus.PENDING,
        )
        return task

    async def get_owned_or_404(self, task_id: uuid.UUID, owner_id: uuid.UUID) -> Task:
        task = await self.tasks.get_owned(task_id, owner_id)
        if task is None:
            raise NotFoundError("Task", str(task_id))
        return task

    async def list_for_owner(
        self,
        owner_id: uuid.UUID,
        page: int,
        page_size: int,
        status: TaskStatus | None = None,
        repository_id: uuid.UUID | None = None,
    ) -> PageResult[Task]:
        return await self.tasks.list_for_owner(
            owner_id, page=page, page_size=page_size, status=status, repository_id=repository_id
        )

    async def cancel(self, task: Task) -> Task:
        return await self.tasks.update(task, status=TaskStatus.CANCELLED)
