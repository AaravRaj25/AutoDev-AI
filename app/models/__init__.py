"""Import all models here so Base.metadata is fully populated for Alembic."""
from app.models.agent_run import AgentRun  # noqa: F401
from app.models.conversation import Conversation  # noqa: F401
from app.models.memory import Memory  # noqa: F401
from app.models.message import Message  # noqa: F401
from app.models.repository import Repository  # noqa: F401
from app.models.task import Task  # noqa: F401
from app.models.user import User  # noqa: F401
from app.models.workflow_execution import WorkflowExecution  # noqa: F401

__all__ = [
    "AgentRun",
    "Conversation",
    "Memory",
    "Message",
    "Repository",
    "Task",
    "User",
    "WorkflowExecution",
]
