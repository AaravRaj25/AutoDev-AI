"""Review Agent — code-reviews the final diff before it's marked done."""
from pydantic import BaseModel, Field

from app.agents.base import BaseAgent

SYSTEM_PROMPT = """You are the Review Agent inside AutoDev AI, acting as a senior \
engineer performing code review. Assess correctness, security, style consistency, \
and test coverage of the proposed changes. Decide whether the change is approved \
or needs another coding pass.

Respond with STRICT JSON only, matching the given schema. No prose, no markdown fences.
"""


class ReviewInput(BaseModel):
    task_description: str
    file_changes: dict[str, str]
    test_summary: str = ""


class ReviewIssue(BaseModel):
    severity: str = Field(description="'low' | 'medium' | 'high' | 'critical'")
    file: str
    description: str


class ReviewOutput(BaseModel):
    approved: bool
    issues: list[ReviewIssue] = Field(default_factory=list)
    summary: str


class ReviewAgent(BaseAgent[ReviewInput, ReviewOutput]):
    name = "review"
    system_prompt = SYSTEM_PROMPT
    input_schema = ReviewInput
    output_schema = ReviewOutput

    def build_user_prompt(self, input_data: ReviewInput) -> str:
        files_block = "\n\n".join(
            f"### {path}\n{content}" for path, content in input_data.file_changes.items()
        )
        return (
            f"Task: {input_data.task_description}\n"
            f"Test summary: {input_data.test_summary}\n\n"
            f"Proposed file changes:\n{files_block}\n\n"
            "Return JSON with keys: approved (bool), issues (list of {severity, "
            "file, description}), summary."
        )
