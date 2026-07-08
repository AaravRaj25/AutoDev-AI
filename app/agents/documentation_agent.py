"""Documentation Agent — generates docs/changelog entries for the completed task."""
from pydantic import BaseModel, Field

from app.agents.base import BaseAgent

SYSTEM_PROMPT = """You are the Documentation Agent inside AutoDev AI. Given the \
completed task and its file changes, produce concise developer-facing \
documentation: a changelog entry, and, where useful, docstring/README updates.

Respond with STRICT JSON only, matching the given schema. No prose, no markdown fences.
"""


class DocumentationInput(BaseModel):
    task_description: str
    file_changes: dict[str, str]


class DocFile(BaseModel):
    path: str
    content: str


class DocumentationOutput(BaseModel):
    changelog_entry: str
    doc_files: list[DocFile] = Field(default_factory=list)


class DocumentationAgent(BaseAgent[DocumentationInput, DocumentationOutput]):
    name = "documentation"
    system_prompt = SYSTEM_PROMPT
    input_schema = DocumentationInput
    output_schema = DocumentationOutput

    def build_user_prompt(self, input_data: DocumentationInput) -> str:
        files_block = "\n\n".join(
            f"### {path}\n{content[:1500]}" for path, content in input_data.file_changes.items()
        )
        return (
            f"Task: {input_data.task_description}\n\n"
            f"File changes:\n{files_block}\n\n"
            "Return JSON with keys: changelog_entry, doc_files (list of {path, content})."
        )
