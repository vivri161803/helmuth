import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import openai
from openai import AsyncOpenAI

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
RETRY_DELAYS_SECONDS = (1.0, 4.0, 16.0)
REQUEST_TIMEOUT_SECONDS = 60.0


class ModelUnavailable(Exception):
    def __init__(self, message: str = "The model provider is unavailable") -> None:
        super().__init__(message)


def create_client(base_url: str, api_key: str) -> AsyncOpenAI:
    return AsyncOpenAI(
        base_url=base_url, api_key=api_key, timeout=REQUEST_TIMEOUT_SECONDS, max_retries=0
    )


def provider_options(base_url: str) -> dict[str, Any]:
    if base_url.rstrip("/") == OPENROUTER_BASE_URL:
        return {"provider": {"data_collection": "deny", "require_parameters": True}}
    return {}


def _retryable(error: Exception) -> bool:
    if isinstance(error, openai.APITimeoutError | openai.APIConnectionError):
        return True
    if isinstance(error, openai.RateLimitError):
        return True
    return isinstance(error, openai.APIStatusError) and error.status_code >= 500


async def with_retries[T](operation: Callable[[], Awaitable[T]]) -> T:
    for delay in (*RETRY_DELAYS_SECONDS, None):
        try:
            return await operation()
        except openai.OpenAIError as error:
            if not _retryable(error) or delay is None:
                raise ModelUnavailable() from error
            await asyncio.sleep(delay)
    raise ModelUnavailable()


def reported_cost(usage: Any) -> float | None:
    cost = getattr(usage, "cost", None)
    if cost is None and getattr(usage, "model_extra", None):
        cost = usage.model_extra.get("cost")
    return float(cost) if cost is not None else None
