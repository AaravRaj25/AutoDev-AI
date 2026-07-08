"""WorkflowExecution model — one run of the LangGraph pipeline for a Task."""
from __future__ import annotations

import enum
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import JSON, ForeignKey, Text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, GUID, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.task import Task


class WorkflowStatus(str, enum.Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class WorkflowExecution(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "workflow_executions"

    task_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[WorkflowStatus] = mapped_column(
        SAEnum(WorkflowStatus, name="workflow_status"),
        default=WorkflowStatus.QUEUED,
        nullable=False,
    )
    current_node: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Full LangGraph state snapshot at the end of the run (or latest checkpoint).
    state_snapshot: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    # Ordered list of {node, status, started_at, finished_at} for the UI timeline.
    node_history: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    task: Mapped["Task"] = relationship(back_populates="workflow_executions")

    def __repr__(self) -> str:
        return f"<WorkflowExecution id={self.id} status={self.status}>"
