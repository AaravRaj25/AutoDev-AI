"""Data access for AgentRun."""
import uuid

from sqlalchemy import select

from app.models.agent_run import AgentRun
from app.repositories.base import BaseRepository


class AgentRunRepository(BaseRepository[AgentRun]):
    model = AgentRun

    async def list_for_task(self, task_id: uuid.UUID) -> list[AgentRun]:
        result = await self.db.execute(
            select(AgentRun).where(AgentRun.task_id == task_id).order_by(AgentRun.created_at.asc())
        )
        return list(result.scalars().all())
