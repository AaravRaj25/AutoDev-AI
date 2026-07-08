"""Task request/response schemas."""
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.task import TaskPriority, TaskStatus


class TaskCreate(BaseModel):
    repository_id: uuid.UUID
    title: str = Field(min_length=1, max_length=500)
    description: str = Field(min_length=1, description="Natural-language task, e.g. 'Add JWT authentication'")
    priority: TaskPriority = TaskPriority.NORMAL


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    owner_id: uuid.UUID
    repository_id: uuid.UUID
    title: str
    description: str
    status: TaskStatus
    priority: TaskPriority
    plan: dict | None
    result_summary: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class TaskStatusRead(BaseModel):
    id: uuid.UUID
    status: TaskStatus
    current_node: str | None = None
    node_history: list = Field(default_factory=list)
