"""Coding Agent — writes/modifies source files to implement a plan step."""
from pydantic import BaseModel, Field

from app.agents.base import BaseAgent

SYSTEM_PROMPT = """You are the Coding Agent inside AutoDev AI. You write production-quality \
code changes to implement one plan step, respecting the repository's existing \
conventions and integration points. Always include full file contents for any \
file you create or modify (never diffs, never partial snippets with '...').

Respond with STRICT JSON only, matching the given schema. No prose, no markdown fences.
"""


class CodingInput(BaseModel):
    plan_step_description: str
    conventions: list[str] = Field(default_factory=list)
    integration_points: list[str] = Field(default_factory=list)
    relevant_file_contents: dict[str, str] = Field(default_factory=dict)


class FileChange(BaseModel):
    path: str
    action: str = Field(description="'create' | 'modify' | 'delete'")
    content: str = Field(default="", description="Full new file content; empty for delete")
    explanation: str = ""


class CodingOutput(BaseModel):
    file_changes: list[FileChange]
    summary: str


class CodingAgent(BaseAgent[CodingInput, CodingOutput]):
    name = "coding"
    system_prompt = SYSTEM_PROMPT
    input_schema = CodingInput
    output_schema = CodingOutput
    temperature = 0.1

    def build_user_prompt(self, input_data: CodingInput) -> str:
        files_block = "\n\n".join(
            f"### {path}\n{content}" for path, content in input_data.relevant_file_contents.items()
        )
        return (
            f"Plan step: {input_data.plan_step_description}\n"
            f"Conventions to follow: {input_data.conventions}\n"
            f"Integration points: {input_data.integration_points}\n\n"
            f"Existing relevant files:\n{files_block}\n\n"
            "Return JSON with keys: file_changes (list of {path, action, content, "
            "explanation}), summary."
        )
