"""Debug Agent — diagnoses and fixes failing tests / runtime errors."""
from pydantic import BaseModel, Field

from app.agents.base import BaseAgent

SYSTEM_PROMPT = """You are the Debug Agent inside AutoDev AI. You are given a test/run \
failure (stack trace or pytest output) plus the relevant file contents. Diagnose \
the root cause and produce corrected full file contents that fix it.

Respond with STRICT JSON only, matching the given schema. No prose, no markdown fences.
"""


class DebugInput(BaseModel):
    error_output: str
    relevant_file_contents: dict[str, str] = Field(default_factory=dict)
    attempt_number: int = 1


class FixedFile(BaseModel):
    path: str
    content: str


class DebugOutput(BaseModel):
    root_cause: str
    fixed_files: list[FixedFile]
    confidence: str = Field(description="'low' | 'medium' | 'high'")


class DebugAgent(BaseAgent[DebugInput, DebugOutput]):
    name = "debug"
    system_prompt = SYSTEM_PROMPT
    input_schema = DebugInput
    output_schema = DebugOutput
    temperature = 0.1

    def build_user_prompt(self, input_data: DebugInput) -> str:
        files_block = "\n\n".join(
            f"### {path}\n{content}" for path, content in input_data.relevant_file_contents.items()
        )
        return (
            f"Attempt #{input_data.attempt_number}\n"
            f"Error output:\n{input_data.error_output}\n\n"
            f"Relevant files:\n{files_block}\n\n"
            "Return JSON with keys: root_cause, fixed_files (list of {path, content}), "
            "confidence."
        )
