"""Abstract base class for all AutoDev AI agents.

Every agent has: a system prompt, a Pydantic input schema, a Pydantic output
schema, an async `execute` method, and structured logging around each call.
Subclasses only need to define `name`, `system_prompt`, `input_schema`,
`output_schema`, and implement `build_user_prompt` + `parse_output`.
"""
import json
import time
from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from pydantic import BaseModel

from app.core.config import settings
from app.core.exceptions import AgentExecutionError
from app.core.logging import get_logger
from app.utils.llm_client import complete

InputT = TypeVar("InputT", bound=BaseModel)
OutputT = TypeVar("OutputT", bound=BaseModel)

logger = get_logger(__name__)


class AgentResult(BaseModel, Generic[OutputT]):
    output: OutputT
    model_used: str
    latency_ms: float
    prompt_tokens: int
    completion_tokens: int


class BaseAgent(ABC, Generic[InputT, OutputT]):
    """Base class every concrete agent extends."""

    name: str
    system_prompt: str
    input_schema: type[InputT]
    output_schema: type[OutputT]
    default_model: str = settings.DEFAULT_LLM_MODEL
    temperature: float = 0.2

    @abstractmethod
    def build_user_prompt(self, input_data: InputT) -> str:
        """Turn the structured input into the user-turn prompt text."""
        raise NotImplementedError

    def parse_output(self, raw_content: str) -> OutputT:
        """Parse the LLM's raw text into the agent's structured output schema.

        Default implementation expects strict JSON matching `output_schema`.
        Override for agents that need custom extraction logic.
        """
        cleaned = raw_content.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise AgentExecutionError(self.name, f"LLM did not return valid JSON: {exc}") from exc
        return self.output_schema.model_validate(data)

    async def execute(self, input_data: InputT) -> AgentResult[OutputT]:
        """Validate input, call the LLM, validate+return structured output."""
        validated_input = self.input_schema.model_validate(input_data)
        user_prompt = self.build_user_prompt(validated_input)

        logger.info("agent_execution_started", agent=self.name)
        start = time.perf_counter()
        try:
            response = await complete(
                system_prompt=self.system_prompt,
                user_prompt=user_prompt,
                model=self.default_model,
                temperature=self.temperature,
            )
            output = self.parse_output(response.content)
        except AgentExecutionError:
            logger.error("agent_execution_failed", agent=self.name)
            raise
        except Exception as exc:  # noqa: BLE001
            logger.error("agent_execution_failed", agent=self.name, error=str(exc))
            raise AgentExecutionError(self.name, str(exc)) from exc

        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.info("agent_execution_completed", agent=self.name, latency_ms=elapsed_ms)

        return AgentResult(
            output=output,
            model_used=response.model,
            latency_ms=response.latency_ms,
            prompt_tokens=response.prompt_tokens,
            completion_tokens=response.completion_tokens,
        )
