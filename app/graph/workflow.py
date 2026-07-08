"""LangGraph workflow: Planner -> Repository -> Coding -> Testing -> (Debug loop) -> Review -> Documentation -> Deployment -> Finish.

The graph is built by `build_workflow_graph(recorder, repo_path)`:
  - `recorder` is an async callback `(agent_name, input_payload, output_payload,
    model, latency_ms, tokens, status, error) -> None` used to persist an
    AgentRun row per node execution (see app/services/workflow_service.py).
  - `repo_path` is the on-disk working copy the Coding/Debug agents' file
    changes are materialized into, so Testing can run real pytest.
"""
from collections.abc import Awaitable, Callable
from typing import Any

from langgraph.graph import END, StateGraph

from app.agents.coding_agent import CodingAgent, CodingInput
from app.agents.debug_agent import DebugAgent, DebugInput
from app.agents.documentation_agent import DocumentationAgent, DocumentationInput
from app.agents.deployment_agent import DeploymentAgent, DeploymentInput
from app.agents.planner_agent import PlannerAgent, PlannerInput
from app.agents.repository_agent import RepositoryAgent, RepositoryAnalysisInput
from app.agents.review_agent import ReviewAgent, ReviewInput
from app.agents.testing_agent import TestingAgent, TestingInput
from app.core.logging import get_logger
from app.graph.state import WorkflowState
from app.utils.sandbox import materialize_files, run_pytest

logger = get_logger(__name__)

RecorderFn = Callable[..., Awaitable[None]]

MAX_DEBUG_ATTEMPTS = 3


def _track(state: WorkflowState, node_name: str) -> None:
    history = list(state.get("node_history", []))
    history.append({"node": node_name})
    state["node_history"] = history
    state["current_node"] = node_name


def build_workflow_graph(recorder: RecorderFn, repo_path: str):
    """Construct and compile the LangGraph StateGraph for the agent pipeline."""

    planner = PlannerAgent()
    repository_agent = RepositoryAgent()
    coding_agent = CodingAgent()
    testing_agent = TestingAgent()
    debug_agent = DebugAgent()
    review_agent = ReviewAgent()
    documentation_agent = DocumentationAgent()
    deployment_agent = DeploymentAgent()

    async def _run_agent(agent, agent_name: str, input_data, state: WorkflowState):
        try:
            result = await agent.execute(input_data)
            await recorder(
                agent_name=agent_name,
                input_payload=input_data.model_dump(mode="json"),
                output_payload=result.output.model_dump(mode="json"),
                model=result.model_used,
                latency_ms=result.latency_ms,
                tokens={
                    "prompt": result.prompt_tokens,
                    "completion": result.completion_tokens,
                },
                status="success",
                error=None,
            )
            return result.output
        except Exception as exc:  # noqa: BLE001
            await recorder(
                agent_name=agent_name,
                input_payload=input_data.model_dump(mode="json"),
                output_payload=None,
                model=None,
                latency_ms=0.0,
                tokens=None,
                status="failed",
                error=str(exc),
            )
            state["status"] = "failed"
            state["error_message"] = str(exc)
            raise

    async def planner_node(state: WorkflowState) -> dict[str, Any]:
        _track(state, "planner")
        output = await _run_agent(
            planner,
            "planner",
            PlannerInput(
                task_title=state["task_title"],
                task_description=state["task_description"],
                repository_summary=state.get("repository_summary", ""),
            ),
            state,
        )
        return {"plan": output.model_dump(mode="json")}

    async def repository_node(state: WorkflowState) -> dict[str, Any]:
        _track(state, "repository")
        step_desc = "; ".join(s["description"] for s in state["plan"]["steps"])
        output = await _run_agent(
            repository_agent,
            "repository",
            RepositoryAnalysisInput(
                file_tree=state.get("file_tree", ""),
                relevant_file_contents=state.get("relevant_file_contents", {}),
                plan_step_description=step_desc,
            ),
            state,
        )
        return {"repo_analysis": output.model_dump(mode="json")}

    async def coding_node(state: WorkflowState) -> dict[str, Any]:
        _track(state, "coding")
        step_desc = "; ".join(s["description"] for s in state["plan"]["steps"])
        output = await _run_agent(
            coding_agent,
            "coding",
            CodingInput(
                plan_step_description=step_desc,
                conventions=state["repo_analysis"].get("conventions", []),
                integration_points=state["repo_analysis"].get("integration_points", []),
                relevant_file_contents=state.get("relevant_file_contents", {}),
            ),
            state,
        )
        file_changes = [fc for fc in output.model_dump(mode="json")["file_changes"]]
        materialize_files(repo_path, file_changes)
        return {"file_changes": file_changes, "coding_summary": output.summary}

    async def testing_node(state: WorkflowState) -> dict[str, Any]:
        _track(state, "testing")
        changes_map = {fc["path"]: fc["content"] for fc in state["file_changes"]}
        output = await _run_agent(
            testing_agent,
            "testing",
            TestingInput(summary_of_changes=state["coding_summary"], file_changes=changes_map),
            state,
        )
        test_files = [tf.model_dump(mode="json") if hasattr(tf, "model_dump") else tf for tf in output.test_files]
        materialize_files(
            repo_path,
            [{"path": tf["path"], "action": "create", "content": tf["content"]} for tf in test_files],
        )
        passed, test_output = await run_pytest(repo_path)
        return {
            "test_files": test_files,
            "tests_passed": passed,
            "test_output": test_output,
            "debug_attempts": state.get("debug_attempts", 0),
        }

    async def debug_node(state: WorkflowState) -> dict[str, Any]:
        _track(state, "debug")
        attempts = state.get("debug_attempts", 0) + 1
        changes_map = {fc["path"]: fc["content"] for fc in state["file_changes"]}
        output = await _run_agent(
            debug_agent,
            "debug",
            DebugInput(
                error_output=state.get("test_output", ""),
                relevant_file_contents=changes_map,
                attempt_number=attempts,
            ),
            state,
        )
        fixed = [ff.model_dump(mode="json") if hasattr(ff, "model_dump") else ff for ff in output.fixed_files]
        materialize_files(
            repo_path,
            [{"path": ff["path"], "action": "modify", "content": ff["content"]} for ff in fixed],
        )
        # Merge fixes back into file_changes so Review/Docs see the latest content.
        merged = {fc["path"]: fc for fc in state["file_changes"]}
        for ff in fixed:
            merged[ff["path"]] = {"path": ff["path"], "action": "modify", "content": ff["content"], "explanation": "debug fix"}

        passed, test_output = await run_pytest(repo_path)
        return {
            "file_changes": list(merged.values()),
            "debug_attempts": attempts,
            "tests_passed": passed,
            "test_output": test_output,
        }

    async def review_node(state: WorkflowState) -> dict[str, Any]:
        _track(state, "review")
        changes_map = {fc["path"]: fc["content"] for fc in state["file_changes"]}
        output = await _run_agent(
            review_agent,
            "review",
            ReviewInput(
                task_description=state["task_description"],
                file_changes=changes_map,
                test_summary=state.get("test_output", "")[:2000],
            ),
            state,
        )
        return {
            "review_approved": output.approved,
            "review_issues": [i.model_dump(mode="json") for i in output.issues],
            "review_attempts": state.get("review_attempts", 0) + 1,
        }

    async def documentation_node(state: WorkflowState) -> dict[str, Any]:
        _track(state, "documentation")
        changes_map = {fc["path"]: fc["content"] for fc in state["file_changes"]}
        output = await _run_agent(
            documentation_agent,
            "documentation",
            DocumentationInput(task_description=state["task_description"], file_changes=changes_map),
            state,
        )
        return {
            "changelog_entry": output.changelog_entry,
            "doc_files": [d.model_dump(mode="json") for d in output.doc_files],
        }

    async def deployment_node(state: WorkflowState) -> dict[str, Any]:
        _track(state, "deployment")
        changes_map = {fc["path"]: fc["content"] for fc in state["file_changes"]}
        output = await _run_agent(
            deployment_agent,
            "deployment",
            DeploymentInput(task_description=state["task_description"], file_changes=changes_map),
            state,
        )
        return {"deployment_plan": output.model_dump(mode="json"), "status": "completed"}

    def route_after_testing(state: WorkflowState) -> str:
        if state.get("tests_passed"):
            return "review"
        if state.get("debug_attempts", 0) >= state.get("max_debug_attempts", MAX_DEBUG_ATTEMPTS):
            return "review"  # exhausted retries: still route to review, which will flag issues
        return "debug"

    def route_after_debug(state: WorkflowState) -> str:
        if state.get("tests_passed"):
            return "review"
        if state.get("debug_attempts", 0) >= state.get("max_debug_attempts", MAX_DEBUG_ATTEMPTS):
            return "review"
        return "debug"

    MAX_REVIEW_ATTEMPTS = 2

    def route_after_review(state: WorkflowState) -> str:
        if state.get("review_approved"):
            return "documentation"
        if state.get("review_attempts", 0) >= MAX_REVIEW_ATTEMPTS:
            # Exhausted rework attempts: proceed to documentation with issues
            # recorded on the task rather than looping forever.
            return "documentation"
        return "coding"

    graph = StateGraph(WorkflowState)
    graph.add_node("planner", planner_node)
    graph.add_node("repository", repository_node)
    graph.add_node("coding", coding_node)
    graph.add_node("testing", testing_node)
    graph.add_node("debug", debug_node)
    graph.add_node("review", review_node)
    graph.add_node("documentation", documentation_node)
    graph.add_node("deployment", deployment_node)

    graph.set_entry_point("planner")
    graph.add_edge("planner", "repository")
    graph.add_edge("repository", "coding")
    graph.add_edge("coding", "testing")
    graph.add_conditional_edges("testing", route_after_testing, {"review": "review", "debug": "debug"})
    graph.add_conditional_edges("debug", route_after_debug, {"review": "review", "debug": "debug"})
    graph.add_conditional_edges(
        "review", route_after_review, {"documentation": "documentation", "coding": "coding"}
    )
    graph.add_edge("documentation", "deployment")
    graph.add_edge("deployment", END)

    return graph.compile()
