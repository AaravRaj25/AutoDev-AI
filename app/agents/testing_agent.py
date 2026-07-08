"""Testing Agent — writes and reports on pytest coverage for a code change."""
from pydantic import BaseModel, Field

from app.agents.base import BaseAgent

SYSTEM_PROMPT = """You are the Testing Agent inside AutoDev AI. Given a set of code \
changes, write pytest tests covering the new/changed behavior (happy path, edge \
cases, and failure modes). Also report whether existing tests are likely to be \
broken by the change.

Respond with STRICT JSON only, matching the given schema. No prose, no markdown fences.
"""


class TestingInput(BaseModel):
    summary_of_changes: str
    file_changes: dict[str, str] = Field(description="path -> full new content")


class TestFile(BaseModel):
    path: str
    content: str


class TestingOutput(BaseModel):
    test_files: list[TestFile]
    potentially_broken_areas: list[str] = Field(default_factory=list)
    coverage_notes: str = ""


class TestingAgent(BaseAgent[TestingInput, TestingOutput]):
    name = "testing"
    system_prompt = SYSTEM_PROMPT
    input_schema = TestingInput
    output_schema = TestingOutput

    def build_user_prompt(self, input_data: TestingInput) -> str:
        files_block = "\n\n".join(
            f"### {path}\n{content}" for path, content in input_data.file_changes.items()
        )
        return (
            f"Summary of changes: {input_data.summary_of_changes}\n\n"
            f"Changed files:\n{files_block}\n\n"
            "Return JSON with keys: test_files (list of {path, content}), "
            "potentially_broken_areas, coverage_notes."
        )
