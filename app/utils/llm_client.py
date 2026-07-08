"""Unified LLM client via LiteLLM (routes to OpenAI/Anthropic by model name)."""
import time
from dataclasses import dataclass
from typing import Any

import litellm
from litellm import acompletion
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.core.config import settings
from app.core.exceptions import LLMProviderError
from app.core.logging import get_logger

logger = get_logger(__name__)

litellm.telemetry = False
litellm.api_key = settings.OPENAI_API_KEY


@dataclass
class LLMResponse:
    content: str
    model: str
    latency_ms: float
    prompt_tokens: int
    completion_tokens: int


class RetryableLLMError(Exception):
    """Raised on transient LLM errors so tenacity can retry."""


@retry(
    stop=stop_after_attempt(settings.LLM_MAX_RETRIES),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type(RetryableLLMError),
    reraise=True,
)
async def _call_llm(model: str, messages: list[dict[str, str]], temperature: float, **kwargs: Any):
    try:
        return await acompletion(
            model=model,
            messages=messages,
            temperature=temperature,
            timeout=settings.LLM_REQUEST_TIMEOUT,
            **kwargs,
        )
    except (litellm.exceptions.RateLimitError, litellm.exceptions.APIConnectionError) as exc:
        raise RetryableLLMError(str(exc)) from exc


async def complete(
    system_prompt: str,
    user_prompt: str,
    model: str | None = None,
    temperature: float = 0.2,
    response_format: dict | None = None,
) -> LLMResponse:
    """Run a single-turn (system + user) completion and return normalized output."""
    model = model or settings.DEFAULT_LLM_MODEL
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    kwargs: dict[str, Any] = {}
    if response_format:
        kwargs["response_format"] = response_format

    start = time.perf_counter()
    try:
        response = await _call_llm(model, messages, temperature, **kwargs)
    except Exception as exc:  # noqa: BLE001 - normalize all provider errors
        logger.error("llm_call_failed", model=model, error=str(exc))
        raise LLMProviderError(str(exc)) from exc
    latency_ms = (time.perf_counter() - start) * 1000

    choice = response.choices[0].message.content or ""
    usage = getattr(response, "usage", None)

    return LLMResponse(
        content=choice,
        model=model,
        latency_ms=latency_ms,
        prompt_tokens=getattr(usage, "prompt_tokens", 0) if usage else 0,
        completion_tokens=getattr(usage, "completion_tokens", 0) if usage else 0,
    )
