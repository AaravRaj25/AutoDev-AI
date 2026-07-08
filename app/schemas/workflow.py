"""Workflow execution request/response schemas."""
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.workflow_execution import WorkflowStatus


class WorkflowExecutionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID
    status: WorkflowStatus
    current_node: str | None
    node_history: list
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class WorkflowExecutionDetail(WorkflowExecutionRead):
    state_snapshot: dict
