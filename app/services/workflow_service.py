"""Orchestrates a single Task through the LangGraph multi-agent workflow,
persisting an AgentRun row per node and a WorkflowExecution row per run.
"""
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.graph.workflow import build_workflow_graph
from app.models.agent_run import AgentName, AgentRunStatus
from app.models.task import Task, TaskStatus
from app.models.workflow_execution import WorkflowStatus
from app.repositories.agent_run_repository import AgentRunRepository
from app.repositories.repository_repository import RepositoryRepository
from app.repositories.task_repository import TaskRepository
from app.repositories.workflow_execution_repository import WorkflowExecutionRepository

logger = get_logger(__name__)


class WorkflowService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.tasks = TaskRepository(db)
        self.repos = RepositoryRepository(db)
        self.agent_runs = AgentRunRepository(db)
        self.workflow_executions = WorkflowExecutionRepository(db)

    async def run_task_workflow(self, task: Task) -> None:
        """Execute the full agent pipeline for a task, updating DB state as it goes."""
        repository = await self.repos.get_by_id(task.repository_id)
        if repository is None:
            await self.tasks.update(task, status=TaskStatus.FAILED, error_message="Repository not found")
            return

        execution = await self.workflow_executions.create(
            task_id=task.id, status=WorkflowStatus.RUNNING
        )
        await self.tasks.update(task, status=TaskStatus.PLANNING)
        await self.db.flush()

        async def recorder(
            agent_name: str,
            input_payload: dict,
            output_payload: dict | None,
            model: str | None,
            latency_ms: float,
            tokens: dict | None,
            status: str,
            error: str | None,
        ) -> None:
            await self.agent_runs.create(
                task_id=task.id,
                agent_name=AgentName(agent_name),
                status=AgentRunStatus.SUCCESS if status == "success" else AgentRunStatus.FAILED,
                input_payload=input_payload,
                output_payload=output_payload,
                model_used=model,
                latency_ms=latency_ms,
                token_usage=tokens,
                error_message=error,
            )
            await self.db.flush()

        graph = build_workflow_graph(recorder=recorder, repo_path=repository.local_path)

        file_tree = "\n".join(repository.repo_metadata.get("file_tree_sample", []))
        initial_state: dict[str, Any] = {
            "task_id": str(task.id),
            "task_title": task.title,
            "task_description": task.description,
            "repository_summary": (
                f"Languages: {repository.repo_metadata.get('language_breakdown', {})}"
            ),
            "file_tree": file_tree,
            "relevant_file_contents": {},
            "debug_attempts": 0,
            "max_debug_attempts": 3,
            "review_attempts": 0,
            "node_history": [],
            "status": "running",
        }

        await self.tasks.update(task, status=TaskStatus.RUNNING)

        try:
            final_state = await graph.ainvoke(initial_state)
        except Exception as exc:  # noqa: BLE001
            logger.error("workflow_failed", task_id=str(task.id), error=str(exc))
            await self.workflow_executions.update(
                execution,
                status=WorkflowStatus.FAILED,
                error_message=str(exc),
                state_snapshot=initial_state,
            )
            await self.tasks.update(task, status=TaskStatus.FAILED, error_message=str(exc))
            return

        node_history = final_state.get("node_history", [])
        review_approved = final_state.get("review_approved", False)
        final_task_status = TaskStatus.COMPLETED if review_approved else TaskStatus.NEEDS_REVIEW

        await self.workflow_executions.update(
            execution,
            status=WorkflowStatus.COMPLETED,
            current_node=final_state.get("current_node"),
            node_history=node_history,
            state_snapshot=_json_safe(final_state),
        )
        await self.tasks.update(
            task,
            status=final_task_status,
            plan=final_state.get("plan"),
            result_summary=final_state.get("coding_summary"),
        )


def _json_safe(state: dict[str, Any]) -> dict[str, Any]:
    """Drop/normalize anything in state that isn't JSON-serializable before persisting."""
    import json

    try:
        json.dumps(state, default=str)
        return state
    except TypeError:
        return {k: v for k, v in state.items() if isinstance(v, (str, int, float, bool, list, dict, type(None)))}
