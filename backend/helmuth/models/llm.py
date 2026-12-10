import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from contextvars import ContextVar
from typing import Any

import openai
from openai import AsyncOpenAI

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
RETRY_DELAYS_SECONDS = (1.0, 4.0, 16.0)
REQUEST_TIMEOUT_SECONDS = 60.0
SYNC_RETRY_DELAYS_SECONDS = (1.0,)
SYNC_DEADLINE_SECONDS = 12.0

_retry_delays: ContextVar[tuple[float, ...]] = ContextVar(
    "retry_delays", default=RETRY_DELAYS_SECONDS
)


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


@asynccontextmanager
async def synchronous_calls() -> AsyncIterator[None]:
    token = _retry_delays.set(SYNC_RETRY_DELAYS_SECONDS)
    try:
        async with asyncio.timeout(SYNC_DEADLINE_SECONDS):
            yield
    except TimeoutError as error:
        raise ModelUnavailable("The model provider did not answer in time") from error
    finally:
        _retry_delays.reset(token)


async def with_retries[T](operation: Callable[[], Awaitable[T]]) -> T:
    for delay in (*_retry_delays.get(), None):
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
