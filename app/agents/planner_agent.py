"""Planner Agent — turns a natural-language task into a concrete step plan."""
from pydantic import BaseModel, Field

from app.agents.base import BaseAgent

SYSTEM_PROMPT = """You are the Planner Agent inside AutoDev AI, an autonomous software \
engineering system. Given a user's task description and a summary of the target \
repository, produce a concrete, ordered implementation plan.

Rules:
- Break the task into 3-8 concrete steps, each independently actionable.
- Identify which files are likely to be created or modified.
- Flag any step that requires running tests or a debug/fix loop.
- Respond with STRICT JSON only, matching the given schema. No prose, no markdown fences.
"""


class PlannerInput(BaseModel):
    task_title: str
    task_description: str
    repository_summary: str = Field(description="Language/framework/file-tree summary")


class PlanStep(BaseModel):
    step_number: int
    description: str
    target_files: list[str] = Field(default_factory=list)
    requires_tests: bool = False


class PlannerOutput(BaseModel):
    steps: list[PlanStep]
    estimated_complexity: str = Field(description="'low' | 'medium' | 'high'")
    risks: list[str] = Field(default_factory=list)


class PlannerAgent(BaseAgent[PlannerInput, PlannerOutput]):
    name = "planner"
    system_prompt = SYSTEM_PROMPT
    input_schema = PlannerInput
    output_schema = PlannerOutput

    def build_user_prompt(self, input_data: PlannerInput) -> str:
        return (
            f"Task title: {input_data.task_title}\n"
            f"Task description: {input_data.task_description}\n"
            f"Repository summary: {input_data.repository_summary}\n\n"
            "Return JSON with keys: steps (list of {step_number, description, "
            "target_files, requires_tests}), estimated_complexity, risks."
        )
