"""Agent execution request/response schemas."""
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.agent_run import AgentName, AgentRunStatus


class AgentRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    task_id: uuid.UUID
    agent_name: AgentName
    status: AgentRunStatus
    input_payload: dict
    output_payload: dict | None
    model_used: str | None
    latency_ms: float | None
    token_usage: dict | None
    error_message: str | None
    created_at: datetime
