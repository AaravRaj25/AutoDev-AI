"""Repository Agent — analyzes repository structure relevant to a plan step."""
from pydantic import BaseModel, Field

from app.agents.base import BaseAgent

SYSTEM_PROMPT = """You are the Repository Agent inside AutoDev AI. You are given a \
file tree and the content of relevant files. Identify the existing patterns, \
conventions, and integration points the Coding Agent must respect (naming \
conventions, frameworks in use, existing auth/db patterns, etc).

Respond with STRICT JSON only, matching the given schema. No prose, no markdown fences.
"""


class RepositoryAnalysisInput(BaseModel):
    file_tree: str
    relevant_file_contents: dict[str, str] = Field(default_factory=dict)
    plan_step_description: str


class RepositoryAnalysisOutput(BaseModel):
    conventions: list[str]
    integration_points: list[str]
    relevant_files: list[str]
    notes: str = ""


class RepositoryAgent(BaseAgent[RepositoryAnalysisInput, RepositoryAnalysisOutput]):
    name = "repository"
    system_prompt = SYSTEM_PROMPT
    input_schema = RepositoryAnalysisInput
    output_schema = RepositoryAnalysisOutput

    def build_user_prompt(self, input_data: RepositoryAnalysisInput) -> str:
        files_block = "\n\n".join(
            f"### {path}\n{content[:2000]}" for path, content in input_data.relevant_file_contents.items()
        )
        return (
            f"Plan step: {input_data.plan_step_description}\n\n"
            f"File tree:\n{input_data.file_tree}\n\n"
            f"Relevant file contents:\n{files_block}\n\n"
            "Return JSON with keys: conventions, integration_points, relevant_files, notes."
        )
