"""Deployment Agent — produces a deployment checklist/plan for the change.

Note: this agent reasons about *how* to deploy (migrations needed, env vars,
rollout order, rollback plan) — it does not itself execute infrastructure
changes. Wiring it to real infra (kubectl, Terraform, CI triggers) is left as
an integration point via `app/workers`.
"""
from pydantic import BaseModel, Field

from app.agents.base import BaseAgent

SYSTEM_PROMPT = """You are the Deployment Agent inside AutoDev AI. Given the final \
approved change set, produce a deployment plan: required migrations, new \
environment variables, rollout steps, and a rollback plan.

Respond with STRICT JSON only, matching the given schema. No prose, no markdown fences.
"""


class DeploymentInput(BaseModel):
    task_description: str
    file_changes: dict[str, str]


class DeploymentOutput(BaseModel):
    requires_migration: bool
    new_env_vars: list[str] = Field(default_factory=list)
    rollout_steps: list[str]
    rollback_plan: str


class DeploymentAgent(BaseAgent[DeploymentInput, DeploymentOutput]):
    name = "deployment"
    system_prompt = SYSTEM_PROMPT
    input_schema = DeploymentInput
    output_schema = DeploymentOutput

    def build_user_prompt(self, input_data: DeploymentInput) -> str:
        files_block = "\n\n".join(
            f"### {path}\n{content[:1000]}" for path, content in input_data.file_changes.items()
        )
        return (
            f"Task: {input_data.task_description}\n\n"
            f"File changes:\n{files_block}\n\n"
            "Return JSON with keys: requires_migration (bool), new_env_vars, "
            "rollout_steps, rollback_plan."
        )
