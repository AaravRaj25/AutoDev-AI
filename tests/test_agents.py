"""Unit tests for BaseAgent JSON parsing and a concrete agent's execute() flow."""
import json
from unittest.mock import AsyncMock, patch

import pytest

from app.agents.planner_agent import PlannerAgent, PlannerInput
from app.core.exceptions import AgentExecutionError
from app.utils.llm_client import LLMResponse

pytestmark = pytest.mark.asyncio


async def test_planner_agent_execute_parses_valid_json():
    fake_output = {
        "steps": [
            {
                "step_number": 1,
                "description": "Add JWT middleware",
                "target_files": ["app/auth/security.py"],
                "requires_tests": True,
            }
        ],
        "estimated_complexity": "medium",
        "risks": ["token expiry edge cases"],
    }
    fake_response = LLMResponse(
        content=json.dumps(fake_output),
        model="gpt-4o-mini",
        latency_ms=42.0,
        prompt_tokens=100,
        completion_tokens=50,
    )

    with patch("app.agents.base.complete", new=AsyncMock(return_value=fake_response)):
        agent = PlannerAgent()
        result = await agent.execute(
            PlannerInput(
                task_title="Add JWT auth",
                task_description="Add JWT authentication to the API",
                repository_summary="FastAPI project",
            )
        )

    assert result.output.estimated_complexity == "medium"
    assert len(result.output.steps) == 1
    assert result.output.steps[0].requires_tests is True
    assert result.model_used == "gpt-4o-mini"


async def test_agent_raises_on_invalid_json():
    fake_response = LLMResponse(
        content="not json at all",
        model="gpt-4o-mini",
        latency_ms=10.0,
        prompt_tokens=10,
        completion_tokens=5,
    )

    with patch("app.agents.base.complete", new=AsyncMock(return_value=fake_response)):
        agent = PlannerAgent()
        with pytest.raises(AgentExecutionError):
            await agent.execute(
                PlannerInput(
                    task_title="Add JWT auth",
                    task_description="Add JWT authentication",
                    repository_summary="FastAPI project",
                )
            )


async def test_agent_strips_markdown_fences():
    fake_output = {
        "steps": [],
        "estimated_complexity": "low",
        "risks": [],
    }
    fenced_content = f"```json\n{json.dumps(fake_output)}\n```"
    fake_response = LLMResponse(
        content=fenced_content, model="gpt-4o-mini", latency_ms=5.0, prompt_tokens=5, completion_tokens=5
    )

    with patch("app.agents.base.complete", new=AsyncMock(return_value=fake_response)):
        agent = PlannerAgent()
        result = await agent.execute(
            PlannerInput(task_title="t", task_description="d", repository_summary="s")
        )

    assert result.output.estimated_complexity == "low"
