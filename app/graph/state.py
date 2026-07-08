"""Shared state object threaded through the LangGraph workflow graph."""
from typing import Any, TypedDict


class WorkflowState(TypedDict, total=False):
    # --- input ---
    task_id: str
    task_title: str
    task_description: str
    repository_summary: str
    file_tree: str
    relevant_file_contents: dict[str, str]

    # --- planner ---
    plan: dict[str, Any]

    # --- repository analysis ---
    repo_analysis: dict[str, Any]

    # --- coding ---
    file_changes: list[dict[str, Any]]
    coding_summary: str

    # --- testing ---
    test_files: list[dict[str, Any]]
    test_output: str
    tests_passed: bool

    # --- debug loop ---
    debug_attempts: int
    max_debug_attempts: int
    last_error: str

    # --- review ---
    review_approved: bool
    review_issues: list[dict[str, Any]]
    review_attempts: int

    # --- documentation ---
    changelog_entry: str
    doc_files: list[dict[str, Any]]

    # --- deployment ---
    deployment_plan: dict[str, Any]

    # --- control / bookkeeping ---
    current_node: str
    node_history: list[dict[str, Any]]
    status: str  # "running" | "completed" | "failed"
    error_message: str | None
